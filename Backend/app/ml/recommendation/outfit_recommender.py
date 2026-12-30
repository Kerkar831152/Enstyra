
from itertools import product
from io import BytesIO
import hashlib
import random
import re
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
    urlopen,
)
from urllib.parse import urlparse

import numpy as np
import torch
import torch.nn.functional as F

from PIL import Image, UnidentifiedImageError

from fitcheck.embed import PREPROCESS, to_rgb
from fitcheck.model import CATEGORY_INDEX

from app.ml.recommendation.model_v2_loader import load_model_v2
from app.ml.recommendation.model_loader import load_recommendation_models
from app.ml.recommendation.product_image_search import (
    build_search_query,
    search_product_images,
)


DEVICE = torch.device("cpu")
MAX_IMAGE_SIZE = 10 * 1024 * 1024
MAX_CANDIDATES = 200

_previous_recommendations = {}
_recommendation_lock = Lock()
_item_feature_cache = {}
_item_feature_lock = Lock()
MAX_PERSONALIZED_ANCHORS = 6
MAX_EXTERNAL_SEARCHES = 36


CATEGORY_MAP = {
    "tshirt": "tops",
    "tshirts": "tops",
    "shirt": "tops",
    "shirts": "tops",
    "t-shirt": "tops",
    "t-shirts": "tops",
    "tee": "tops",
    "tees": "tops",
    "casual shirt": "tops",
    "overshirt": "tops",
    "overshirts": "tops",
    "top": "tops",
    "tops": "tops",
    "kurta": "tops",
    "kurtas": "tops",
    "kurti": "tops",
    "kurtis": "tops",
    "tunic": "tops",
    "tunics": "tops",
    "sweater": "tops",
    "sweaters": "tops",
    "sweatshirt": "tops",
    "sweatshirts": "tops",
    "bra": "tops",
    "innerwear vests": "tops",

    "trouser": "bottoms",
    "trousers": "bottoms",
    "chino": "bottoms",
    "chinos": "bottoms",
    "pants": "bottoms",
    "jeans": "bottoms",
    "shorts": "bottoms",
    "skirt": "bottoms",
    "skirts": "bottoms",
    "leggings": "bottoms",
    "briefs": "bottoms",
    "bottom": "bottoms",
    "bottoms": "bottoms",

    "jacket": "outerwear",
    "jackets": "outerwear",
    "blazer": "outerwear",
    "blazers": "outerwear",
    "cardigan": "outerwear",
    "cardigans": "outerwear",
    "coat": "outerwear",
    "coats": "outerwear",

    "dress": "all-body",
    "dresses": "all-body",
    "saree": "all-body",
    "sarees": "all-body",
    "nightdress": "all-body",

    "shoe": "shoes",
    "shoes": "shoes",
    "footwear": "shoes",
    "sneaker": "shoes",
    "sneakers": "shoes",
    "loafer": "shoes",
    "loafers": "shoes",
    "boots": "shoes",
    "sandals": "shoes",
    "heels": "shoes",

    "bag": "bags",
    "bags": "bags",
    "hat": "hats",
    "hats": "hats",
    "scarf": "scarves",
    "scarves": "scarves",
    "jewellery": "jewellery",
    "accessories": "accessories",
    "sunglasses": "sunglasses",
}

FASHION_CONTEXT_PRODUCTS = {
    "streetwear": (
        ("oversized T-shirt", "t-shirt", "oversized relaxed-fit"),
        ("hoodie", "sweatshirt", "relaxed-fit hoodie"),
        ("sweatshirt", "sweatshirt", "relaxed-fit sweatshirt"),
        ("cargo trousers", "trousers", "cargo relaxed-fit"),
        ("relaxed-fit jeans", "jeans", "relaxed-fit"),
        ("sneakers", "sneakers", "streetwear sneakers"),
        ("lightweight jacket", "jacket", "lightweight layering"),
        ("cap", "hats", "streetwear cap"),
        ("crossbody bag", "bags", "streetwear crossbody bag"),
    ),
    "college_wear": (
        ("casual T-shirt", "t-shirt", "comfortable everyday casual"),
        ("casual shirt", "casual shirt", "comfortable everyday casual"),
        ("sweatshirt", "sweatshirt", "comfortable college casual"),
        ("jeans", "jeans", "comfortable everyday casual"),
        ("chinos", "chinos", "comfortable everyday casual"),
        ("sneakers", "sneakers", "comfortable college footwear"),
        ("casual shoes", "shoes", "comfortable casual footwear"),
        ("lightweight jacket", "jacket", "lightweight everyday layering"),
    ),
}

FASHION_CONTEXT_LABELS = {
    "streetwear": "streetwear",
    "college_wear": "college wear",
}

COMPATIBLE_CATEGORY_GROUPS = {
    frozenset(("tops", "bottoms")),
    frozenset(("bottoms", "shoes")),
    frozenset(("tops", "outerwear")),
    frozenset(("bottoms", "outerwear")),
    frozenset(("tops", "hats")),
    frozenset(("tops", "bags")),
}

COLOR_TERMS = (
    "black", "white", "cream", "ivory", "beige", "stone", "grey", "gray",
    "charcoal", "navy", "blue", "brown", "tan", "olive", "green", "red",
    "pink", "purple", "yellow", "orange",
)


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def map_category(category):
    normalized = str(category or "").strip().lower()
    return CATEGORY_MAP.get(normalized, "unknown")


def build_description(item):
    parts = [
        item.get("name"),
        item.get("style"),
        item.get("color"),
        item.get("pattern"),
        item.get("season"),
        item.get("category"),
        item.get("occasion"),
        item.get("description"),
    ]

    return " ".join(
        str(part).strip()
        for part in parts
        if part and str(part).strip()
    )


def is_safe_search_thumbnail(image_url):
    parsed_url = urlparse(str(image_url or ""))
    hostname = (parsed_url.hostname or "").lower()

    return (
        parsed_url.scheme == "https"
        and parsed_url.port in (None, 443)
        and parsed_url.username is None
        and parsed_url.password is None
        and (
            hostname.endswith(".gstatic.com")
            or hostname == "gstatic.com"
            or hostname.endswith(".googleusercontent.com")
            or hostname == "googleusercontent.com"
        )
    )


def load_search_thumbnail(item):
    image_url = item.get("external_image_url")
    if not is_safe_search_thumbnail(image_url):
        raise ValueError("Search image is not hosted by a trusted image proxy.")

    request = Request(
        image_url,
        headers={"User-Agent": "ENSTYRA/1.0"},
    )

    try:
        with build_opener(_NoRedirectHandler()).open(
            request,
            timeout=20,
        ) as response:
            image_bytes = response.read(MAX_IMAGE_SIZE + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise ValueError("Could not retrieve the external product image.") from exc

    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise ValueError("External product image exceeds the 10 MB limit.")

    try:
        with Image.open(BytesIO(image_bytes)) as image:
            return to_rgb(image.copy())
    except (OSError, UnidentifiedImageError) as exc:
        raise ValueError("Invalid external product image.") from exc


def load_item_image(item):
    image_path = item.get("image_path")
    image_url = item.get("image_url")
    external_image_url = item.get("external_image_url")

    if image_path:
        try:
            with Image.open(image_path) as image:
                return to_rgb(image.copy())
        except (OSError, UnidentifiedImageError) as exc:
            raise ValueError(
                f"Could not load image for item {item.get('id')}"
            ) from exc

    if external_image_url:
        return load_search_thumbnail(item)

    if not image_url:
        raise ValueError(
            f"No image available for item {item.get('id')}"
        )

    parsed_url = urlparse(image_url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "res.cloudinary.com"
    ):
        raise ValueError(
            "Only HTTPS Cloudinary image URLs are supported."
        )

    request = Request(
        image_url,
        headers={"User-Agent": "ENSTYRA/1.0"},
    )

    try:
        with urlopen(request, timeout=20) as response:
            image_bytes = response.read(MAX_IMAGE_SIZE + 1)
    except Exception as exc:
        raise ValueError(
            f"Could not download image for item {item.get('id')}"
        ) from exc

    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise ValueError("Wardrobe image exceeds the 10 MB limit.")

    try:
        with Image.open(BytesIO(image_bytes)) as image:
            return to_rgb(image.copy())
    except (OSError, UnidentifiedImageError) as exc:
        raise ValueError("Invalid wardrobe image.") from exc


def extract_color_features(image):
    thumbnail = image.convert("RGB").copy()
    thumbnail.thumbnail((300, 300))

    palette_image = thumbnail.quantize(
        colors=5,
        method=Image.Quantize.MEDIANCUT,
    )

    palette = palette_image.getpalette()
    color_counts = palette_image.getcolors()

    if not color_counts or not palette:
        raise ValueError("Could not extract dominant colors.")

    color_counts.sort(key=lambda value: value[0], reverse=True)

    rgb_values = []
    proportions = []

    total = sum(count for count, _ in color_counts)

    for count, palette_index in color_counts[:5]:
        offset = palette_index * 3
        rgb = palette[offset:offset + 3]

        rgb_values.extend(
            channel / 255.0 for channel in rgb
        )

        proportions.append(count / total)

    while len(rgb_values) < 15:
        rgb_values.extend([0.0, 0.0, 0.0])

    while len(proportions) < 5:
        proportions.append(0.0)

    features = np.asarray(
        rgb_values + proportions,
        dtype=np.float32,
    )

    return torch.from_numpy(features)


@torch.inference_mode()
def embed_item(item, clip_model, tokenizer, device):
    image = load_item_image(item)

    pixels = PREPROCESS(image).unsqueeze(0).to(device)

    image_output = clip_model.get_image_features(
        pixel_values=pixels
    )

    if isinstance(image_output, torch.Tensor):
        image_features = image_output
    else:
        image_features = image_output.pooler_output

    description = build_description(item)

    tokens = tokenizer(
        [description],
        padding=True,
        truncation=True,
        max_length=77,
        return_tensors="pt",
    ).to(device)

    text_output = clip_model.get_text_features(**tokens)

    if isinstance(text_output, torch.Tensor):
        text_features = text_output
    else:
        text_features = text_output.pooler_output

    image_features = F.normalize(
        image_features.float(),
        dim=-1,
    )

    text_features = F.normalize(
        text_features.float(),
        dim=-1,
    )

    embedding = torch.cat(
        [image_features, text_features],
        dim=-1,
    ).squeeze(0)

    color_features = extract_color_features(image)

    return embedding, color_features


def cached_item_features(item, clip_model, tokenizer, device):
    cache_key = (
        str(item.get("id")),
        item.get("image_path"),
        item.get("image_url"),
        item.get("external_image_url"),
        build_description(item),
    )

    with _item_feature_lock:
        cached = _item_feature_cache.get(cache_key)
    if cached is not None:
        return cached

    features = embed_item(item, clip_model, tokenizer, device)
    features = (features[0].cpu(), features[1].cpu())

    with _item_feature_lock:
        if len(_item_feature_cache) >= 512:
            _item_feature_cache.pop(next(iter(_item_feature_cache)))
        _item_feature_cache[cache_key] = features

    return features


@torch.inference_mode()
def score_outfit(items, embeddings, colors, model):
    if len(items) < 2:
        raise ValueError("An outfit must contain at least two items.")

    if len(items) != len(embeddings) or len(items) != len(colors):
        raise ValueError("Outfit feature counts do not match.")

    features = torch.stack(embeddings).unsqueeze(0).to(DEVICE)
    color_tensor = torch.stack(colors).unsqueeze(0).to(DEVICE)

    categories = torch.tensor(
        [
            CATEGORY_INDEX.get(
                map_category(item.get("category")),
                CATEGORY_INDEX["unknown"],
            )
            for item in items
        ],
        dtype=torch.long,
        device=DEVICE,
    ).unsqueeze(0)

    mask = torch.ones_like(categories, dtype=torch.bool)

    logits = model.forward_polyvore(
        embeddings=features,
        colors=color_tensor,
        categories=categories,
        mask=mask,
        context_ids=torch.zeros(
            (1, 4),
            dtype=torch.long,
            device=DEVICE,
        ),
        trend_features=torch.zeros(
            (1, 8),
            dtype=torch.float32,
            device=DEVICE,
        ),
    )

    return torch.sigmoid(logits.reshape(-1)[0]).item()


@torch.inference_mode()
def find_least_compatible(items, embeddings, colors, model):
    if len(items) < 3:
        return None

    full_score = score_outfit(
        items,
        embeddings,
        colors,
        model,
    )

    improvements = []

    for index in range(len(items)):
        remaining_items = [
            item for i, item in enumerate(items) if i != index
        ]

        remaining_embeddings = [
            value for i, value in enumerate(embeddings) if i != index
        ]

        remaining_colors = [
            value for i, value in enumerate(colors) if i != index
        ]

        reduced_score = score_outfit(
            remaining_items,
            remaining_embeddings,
            remaining_colors,
            model,
        )

        improvements.append(reduced_score - full_score)

    worst_index = max(
        range(len(improvements)),
        key=improvements.__getitem__,
    )

    return {
        "item_id": items[worst_index].get("id"),
        "name": items[worst_index].get("name"),
        "score_improvement_if_removed": round(
            improvements[worst_index] * 100,
            2,
        ),
    }


def generate_combinations(items, max_candidates=MAX_CANDIDATES):
    tops = []
    bottoms = []
    all_body = []
    shoes = []
    outerwear = []

    for item in items:
        category = map_category(item.get("category"))

        if category == "tops":
            tops.append(item)
        elif category == "bottoms":
            bottoms.append(item)
        elif category == "all-body":
            all_body.append(item)
        elif category == "shoes":
            shoes.append(item)
        elif category == "outerwear":
            outerwear.append(item)

    candidates = []
    seen = set()

    def add_candidate(outfit):
        if len(outfit) < 2:
            return

        key = tuple(str(item["id"]) for item in outfit)

        if key not in seen and len(candidates) < max_candidates:
            seen.add(key)
            candidates.append(outfit)

    for top, bottom in product(tops, bottoms):
        add_candidate([top, bottom])

        for shoe in shoes:
            add_candidate([top, bottom, shoe])

        for jacket in outerwear:
            add_candidate([top, bottom, jacket])

            for shoe in shoes:
                add_candidate([top, bottom, jacket, shoe])

    for top, jacket in product(tops, outerwear):
        add_candidate([top, jacket])

        for shoe in shoes:
            add_candidate([top, jacket, shoe])

    for garment in all_body:
        for shoe in shoes:
            add_candidate([garment, shoe])

        for jacket in outerwear:
            add_candidate([garment, jacket])

            for shoe in shoes:
                add_candidate([garment, jacket, shoe])

    return candidates


def select_fresh_recommendations(
    scored_outfits,
    top_k,
    wardrobe_key,
    saved_signatures=(),
):
    if not scored_outfits:
        return []

    pool_size = min(
        len(scored_outfits),
        max(top_k * 5, top_k),
    )

    pool = scored_outfits[:pool_size]

    def outfit_signature(outfit):
        return tuple(sorted(str(item["id"]) for item in outfit["items"]))

    with _recommendation_lock:
        previous = set(_previous_recommendations.get(wardrobe_key, ()))
        saved = set(saved_signatures)
        unseen = [
            outfit for outfit in pool
            if outfit_signature(outfit) not in previous | saved
        ]
        selected = random.sample(unseen, min(top_k, len(unseen)))

        if len(selected) < top_k:
            selected_signatures = {
                outfit_signature(outfit) for outfit in selected
            }
            remaining = [
                outfit for outfit in pool
                if outfit_signature(outfit) not in selected_signatures | previous
            ]
            selected.extend(
                random.sample(remaining, min(top_k - len(selected), len(remaining)))
            )

        if len(selected) < top_k:
            selected_signatures = {
                outfit_signature(outfit) for outfit in selected
            }
            remaining = [
                outfit for outfit in pool
                if outfit_signature(outfit) not in selected_signatures
            ]
            selected.extend(
                random.sample(remaining, min(top_k - len(selected), len(remaining)))
            )

        selected.sort(
            key=lambda result: result["score"],
            reverse=True,
        )

        _previous_recommendations[wardrobe_key] = tuple(
            outfit_signature(outfit) for outfit in selected
        )

    return selected


def _preference_values(style_preferences, key):
    values = style_preferences.get(key, [])
    if not isinstance(values, list):
        return []
    return [
        str(value).strip()
        for value in values
        if isinstance(value, str) and value.strip()
    ][:3]


def _build_product_search_item(
    product_spec,
    gender,
    preferences,
    fashion_context,
    anchor=None,
):
    styles = _preference_values(preferences, "styles")
    colours = _preference_values(preferences, "colours")
    occasion = preferences.get("occasion")
    description_parts = [FASHION_CONTEXT_LABELS[fashion_context]]

    if anchor:
        anchor_description = " ".join(
            str(value).strip()
            for value in (
                anchor.get("color"),
                anchor.get("pattern"),
                anchor.get("name"),
                anchor.get("category"),
            )
            if value and str(value).strip()
        )
        if anchor_description:
            description_parts.append(
                f"to complete outfits with {anchor_description}"
            )
        if anchor.get("season"):
            description_parts.append(str(anchor["season"]))
    else:
        wardrobe_colours = list(dict.fromkeys(
            str(item.get("color")).strip()
            for item in preferences.get("wardrobe_items", [])
            if item.get("color")
        ))
        if wardrobe_colours:
            description_parts.append(
                "in the palette of " + ", ".join(wardrobe_colours[:4])
            )

    product_name, category, product_style = product_spec
    search_style = ", ".join([product_style, *styles]).strip()

    return {
        "name": product_name,
        "category": category,
        "gender": gender,
        "style": search_style,
        "color": ", ".join(colours),
        "occasion": occasion or "",
        "season": anchor.get("season") if anchor else "",
        "description": " · ".join(description_parts),
    }


def _build_personalized_search_specs(
    wardrobe_items,
    gender,
    preferences,
    fashion_context,
):
    specs = []
    seen_items = set()
    context_products = FASHION_CONTEXT_PRODUCTS[fashion_context]

    for product_spec in context_products:
        specs.append({
            "section": "discover_style",
            "kind": "discovery",
            "search_item": _build_product_search_item(
                product_spec,
                gender,
                preferences,
                fashion_context,
            ),
        })

    for anchor in wardrobe_items:
        item_id = str(anchor.get("id"))
        group = map_category(anchor.get("category"))
        if item_id in seen_items or group == "unknown":
            continue
        seen_items.add(item_id)

        for product_spec in context_products:
            category_group = map_category(product_spec[1])
            if frozenset((group, category_group)) not in COMPATIBLE_CATEGORY_GROUPS:
                continue
            specs.append({
                "section": "complete_wardrobe",
                "kind": "complement",
                "anchor": anchor,
                "search_item": _build_product_search_item(
                    product_spec,
                    gender,
                    preferences,
                    fashion_context,
                    anchor,
                ),
            })

        if len(seen_items) >= MAX_PERSONALIZED_ANCHORS:
            break

    unique_queries = {}
    for spec in specs:
        query_item = spec["search_item"]
        query = build_search_query(query_item)
        if query:
            unique_queries.setdefault(query, query_item)

    allowed_queries = set(list(unique_queries)[:MAX_EXTERNAL_SEARCHES])
    return [
        spec for spec in specs
        if build_search_query(spec["search_item"]) in allowed_queries
    ]


def _search_personalized_products(specs, force_refresh=False):
    query_items = {}
    for spec in specs:
        query_item = spec["search_item"]
        query = build_search_query(query_item)
        if query:
            query_items.setdefault(query, query_item)

    results_by_query = {}
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {}
        for query, item in query_items.items():
            future = (
                executor.submit(
                    search_product_images,
                    item,
                    force_refresh=True,
                )
                if force_refresh
                else executor.submit(search_product_images, item)
            )
            futures[future] = query
        for future in as_completed(futures):
            results_by_query[futures[future]] = future.result()

    return results_by_query


def _product_colour(title):
    normalized = str(title or "").lower()
    return next(
        (
            colour for colour in COLOR_TERMS
            if re.search(rf"\b{re.escape(colour)}\b", normalized)
        ),
        None,
    )


def _make_product_candidate(spec, results):
    result = results[0]
    query_item = spec["search_item"]
    category = query_item["category"]
    title = str(result.get("title") or "").strip()
    if len(title) > 100:
        title = title[:97].rsplit(" ", 1)[0].rstrip() + "..."
    source_key = (
        result.get("image_url")
        or result.get("thumbnail_url")
        or result.get("source_url")
        or title
    )
    product_key = hashlib.sha256(
        f"{category.lower()}|{source_key}".encode("utf-8")
    ).hexdigest()[:20]
    return {
        "id": f"product-{product_key}",
        "name": title or category.title(),
        "category": category,
        "color": (
            _product_colour(title)
            or _product_colour(query_item.get("color"))
        ),
        "style": query_item.get("style") or "",
        "description": query_item.get("description") or (
            query_item.get("occasion") or ""
        ),
        "external_images": results[:10],
        "external_image_url": (
            result.get("thumbnail_url") or result.get("image_url")
        ),
    }


def _is_owned_product(product_item, wardrobe_items):
    product_name = re.sub(
        r"[^a-z0-9]+",
        " ",
        str(product_item.get("name") or "").lower(),
    ).strip()

    for wardrobe_item in wardrobe_items:
        wardrobe_name = re.sub(
            r"[^a-z0-9]+",
            " ",
            str(wardrobe_item.get("name") or "").lower(),
        ).strip()
        if not wardrobe_name:
            continue
        if product_name == wardrobe_name:
            return True
        if len(wardrobe_name.split()) > 1 and wardrobe_name in product_name:
            return True

    return False


def _pair_signature(recommendation):
    return tuple(sorted(str(item["id"]) for item in recommendation["items"]))


def _pair_image_signatures(recommendation):
    return {
        str(image_url)
        for item in recommendation["items"]
        for image in item.get("external_images", [])[:1]
        for key in ("thumbnail_url", "image_url", "source_url")
        for image_url in (image.get(key),)
        if image_url
    }


def _pair_has_duplicate_images(recommendation):
    item_images = [
        {
            str(image.get(key))
            for image in item.get("external_images", [])[:1]
            for key in ("thumbnail_url", "image_url", "source_url")
            if image.get(key)
        }
        for item in recommendation["items"]
    ]
    return any(
        not images or any(
            images.intersection(other_images)
            for other_images in item_images[index + 1:]
        )
        for index, images in enumerate(item_images)
    )


def _select_personalized_pairs(
    scored_pairs,
    top_k,
    key,
    saved_signatures,
    excluded_product_ids=(),
    excluded_image_signatures=(),
):
    if not scored_pairs:
        return []

    pool = sorted(
        scored_pairs,
        key=lambda recommendation: (
            -recommendation["score"],
            _pair_signature(recommendation),
        ),
    )[:min(len(scored_pairs), max(top_k * 8, top_k))]

    with _recommendation_lock:
        previous = set(_previous_recommendations.get(key, ()))
        saved = {
            tuple(sorted(str(signature).split("|")))
            for signature in saved_signatures
            if signature
        }
        excluded_products = set(excluded_product_ids)
        excluded_images = set(excluded_image_signatures)

        def choose(candidates, allow_previous=False, preselected=()):
            candidates = list(candidates)
            selected = list(preselected)
            selected_signatures = {_pair_signature(item) for item in selected}
            used_products = {
                str(item["id"])
                for recommendation in selected
                for item in recommendation["items"]
            }
            used_images = {
                image
                for recommendation in selected
                for image in _pair_image_signatures(recommendation)
            }
            category_pair_counts = {}
            for recommendation in selected:
                categories = tuple(sorted(
                    map_category(item.get("category"))
                    for item in recommendation["items"]
                ))
                category_pair_counts[categories] = (
                    category_pair_counts.get(categories, 0) + 1
                )

            for candidate in candidates:
                signature = _pair_signature(candidate)
                if signature in selected_signatures:
                    continue
                if not allow_previous and signature in previous:
                    continue
                if signature in saved:
                    continue

                product_ids = {str(item["id"]) for item in candidate["items"]}
                image_signatures = _pair_image_signatures(candidate)
                if _pair_has_duplicate_images(candidate):
                    continue
                if excluded_products.intersection(product_ids):
                    continue
                if excluded_images.intersection(image_signatures):
                    continue
                if used_products.intersection(product_ids):
                    continue
                if used_images.intersection(image_signatures):
                    continue

                categories = tuple(sorted(
                    map_category(item.get("category"))
                    for item in candidate["items"]
                ))
                if category_pair_counts.get(categories, 0) >= 2:
                    continue

                selected.append(candidate)
                selected_signatures.add(signature)
                used_products.update(product_ids)
                used_images.update(image_signatures)
                category_pair_counts[categories] = (
                    category_pair_counts.get(categories, 0) + 1
                )
                if len(selected) >= top_k:
                    break

            return selected

        selected = choose(pool)
        if len(selected) < top_k:
            selected = choose(
                pool,
                allow_previous=True,
                preselected=selected,
            )

        selected.sort(
            key=lambda recommendation: recommendation["score"],
            reverse=True,
        )
        _previous_recommendations[key] = tuple(
            _pair_signature(recommendation) for recommendation in selected
        )

    return selected


def _build_styling_note(products, score, preferences, inspired_by=None):
    colours = [item["color"] for item in products if item.get("color")]
    palette = " and ".join(colours)
    categories = [
        item.get("category") or "clothing piece"
        for item in products
    ]
    styles = _preference_values(preferences, "styles")
    style = styles[0] if styles else ""
    occasion = preferences.get("occasion") or ""
    fashion_context = FASHION_CONTEXT_LABELS[
        preferences.get("fashion_context", "streetwear")
    ]

    if inspired_by:
        anchor = " ".join(
            str(value)
            for value in (
                inspired_by.get("color"),
                inspired_by.get("name"),
                inspired_by.get("category"),
            )
            if value
        )
        basis = (
            f"These {categories[0]} and {categories[1]} were selected "
            f"around your {anchor} for {fashion_context}. "
        )
    else:
        basis = (
            f"The {categories[0]} and {categories[1]} make a "
            f"{fashion_context} pairing. "
        )

    color_note = (
        f"The {palette} tones bring visual continuity. "
        if palette
        else "Their visual features scored well together. "
    )
    style_note = (
        f"It suits your {style} style"
        if style
        else "It adds a new category combination"
    )
    occasion_note = f" for {occasion.lower()}" if occasion else ""
    return (
        f"{basis}{color_note}{style_note}{occasion_note}. Outfit Transformer "
        f"V2 scored these products {score:.1f}%."
    )


def recommend_personalized_products(
    wardrobe_items,
    user_id,
    gender=None,
    style_preferences=None,
    top_k=10,
    saved_signatures=(),
    fashion_context="streetwear",
    force_refresh_external_images=False,
):
    if top_k < 1:
        raise ValueError("top_k must be at least 1.")
    if fashion_context not in FASHION_CONTEXT_PRODUCTS:
        raise ValueError("Fashion context must be streetwear or college_wear.")

    preferences = dict(style_preferences or {})
    preferences["wardrobe_items"] = wardrobe_items
    preferences["fashion_context"] = fashion_context
    specs = _build_personalized_search_specs(
        wardrobe_items,
        gender,
        preferences,
        fashion_context,
    )

    results_by_query = _search_personalized_products(
        specs,
        force_refresh=force_refresh_external_images,
    )

    products_by_anchor = {}
    discovery_products = []
    seen_products = set()

    for spec in specs:
        query = build_search_query(spec["search_item"])
        results = results_by_query.get(query, [])
        if not results:
            continue
        candidate = _make_product_candidate(spec, results)

        if spec["kind"] == "complement":
            if _is_owned_product(candidate, wardrobe_items):
                continue
            anchor_id = str(spec["anchor"]["id"])
            products_by_anchor.setdefault(anchor_id, [])
            product_key = (anchor_id, candidate["id"])
            if product_key not in seen_products:
                seen_products.add(product_key)
                products_by_anchor[anchor_id].append(candidate)
        elif spec["kind"] == "discovery":
            if _is_owned_product(candidate, wardrobe_items):
                continue
            if candidate["id"] not in seen_products:
                seen_products.add(candidate["id"])
                discovery_products.append(candidate)

    if not products_by_anchor and len(discovery_products) < 2:
        return {
            "model": "ENSTYRA Outfit Compatibility V2",
            "model_epoch": None,
            "recommendations": [],
            "fashion_context": fashion_context,
            "recommendation_sections": [
                {
                    "id": "complete_wardrobe",
                    "title": "Complete Your Wardrobe",
                    "recommendations": [],
                    "message": "No complementary product listings are available yet.",
                },
                {
                    "id": "discover_style",
                    "title": "Discover Your Style",
                    "recommendations": [],
                    "message": "No suitable external product listings are available yet.",
                },
            ],
        }

    model, metadata = load_model_v2()
    model = model.to(DEVICE)
    model.eval()
    clip_model, tokenizer, clip_device = load_recommendation_models()

    feature_cache = {}

    def item_features(item):
        key = (str(item["id"]), build_description(item))
        if key not in feature_cache:
            feature_cache[key] = cached_item_features(
                item,
                clip_model,
                tokenizer,
                clip_device,
            )
        return feature_cache[key]

    prepared_products = {}
    for product_item in discovery_products + [
        product
        for products in products_by_anchor.values()
        for product in products
    ]:
        if product_item["id"] in prepared_products:
            continue
        try:
            item_features(product_item)
            prepared_products[product_item["id"]] = product_item
        except ValueError as exc:
            print(
                f"Skipping unavailable SerpAPI image for "
                f"{product_item.get('category')}: {exc}"
            )

    complete_pairs = []
    for anchor in wardrobe_items[:MAX_PERSONALIZED_ANCHORS]:
        anchor_id = str(anchor.get("id"))
        candidates = [
            product
            for product in products_by_anchor.get(anchor_id, [])
            if product["id"] in prepared_products
        ]
        if not candidates:
            continue

        for first, second in product(candidates, repeat=2):
            if first["id"] >= second["id"]:
                continue
            if frozenset((
                map_category(first["category"]),
                map_category(second["category"]),
            )) not in COMPATIBLE_CATEGORY_GROUPS:
                continue

            outfit_items = [first, second]
            feature_tuples = [item_features(first), item_features(second)]
            score = score_outfit(
                outfit_items,
                [features[0] for features in feature_tuples],
                [features[1] for features in feature_tuples],
                model,
            )
            complete_pairs.append({
                "items": [first, second],
                "score": score,
                "inspired_by": {
                    "id": anchor.get("id"),
                    "name": anchor.get("name"),
                    "category": anchor.get("category"),
                    "color": anchor.get("color"),
                },
            })

    discovery_pairs = []
    for first, second in product(
        discovery_products,
        discovery_products,
    ):
        if first["id"] >= second["id"]:
            continue
        if first["id"] not in prepared_products or second["id"] not in prepared_products:
            continue
        if frozenset((
            map_category(first["category"]),
            map_category(second["category"]),
        )) not in COMPATIBLE_CATEGORY_GROUPS:
            continue

        feature_tuples = [item_features(first), item_features(second)]
        score = score_outfit(
            [first, second],
            [features[0] for features in feature_tuples],
            [features[1] for features in feature_tuples],
            model,
        )
        discovery_pairs.append({
            "items": [first, second],
            "score": score,
            "inspired_by": None,
        })

    sections = []
    selected_product_ids = set()
    selected_image_signatures = set()
    for section_id, title, scored_pairs in (
        ("complete_wardrobe", "Complete Your Wardrobe", complete_pairs),
        ("discover_style", "Discover Your Style", discovery_pairs),
    ):
        selected = _select_personalized_pairs(
            scored_pairs,
            top_k,
            (user_id, fashion_context, section_id),
            saved_signatures,
            excluded_product_ids=selected_product_ids,
            excluded_image_signatures=selected_image_signatures,
        )
        recommendations = []
        for suggestion in selected:
            selected_product_ids.update(
                str(item["id"]) for item in suggestion["items"]
            )
            selected_image_signatures.update(
                _pair_image_signatures(suggestion)
            )
            items = [
                {
                    "id": item["id"],
                    "name": item["name"],
                    "category": item["category"],
                    "color": item.get("color"),
                    "style": item.get("style"),
                    "description": item.get("description"),
                    "external_images": item["external_images"][:1],
                }
                for item in suggestion["items"]
            ]
            score = round(suggestion["score"] * 100, 2)
            item_ids = sorted(item["id"] for item in items)
            recommendation_id = "pair-" + hashlib.sha256(
                "|".join(item_ids).encode("utf-8")
            ).hexdigest()[:16]
            title_text = " + ".join(item["name"] for item in items)
            inspired_by = suggestion["inspired_by"]
            recommendations.append({
                "id": recommendation_id,
                "saved_signature": "|".join(item_ids),
                "pairing_title": title_text,
                "recommendation_type": section_id,
                "items": items,
                "compatibility_score": score,
                "inspired_by": inspired_by,
                "styling_note": _build_styling_note(
                    suggestion["items"],
                    score,
                    preferences,
                    inspired_by,
                ),
            })

        sections.append({
            "id": section_id,
            "title": title,
            "recommendations": recommendations,
            "message": (
                "Add wardrobe pieces to get recommendations inspired by your closet."
                if section_id == "complete_wardrobe" and not wardrobe_items
                else ""
            ),
        })

    combined = [
        recommendation
        for section in sections
        for recommendation in section["recommendations"]
    ]
    return {
        "model": "ENSTYRA Outfit Compatibility V2",
        "model_epoch": metadata["epoch"],
        "recommendation_sections": sections,
        "recommendations": combined,
        "fashion_context": fashion_context,
        "message": (
            "No suitable product pairings were found for these preferences."
            if not combined
            else ""
        ),
    }


def recommend_outfits(wardrobe_items, top_k=5):
    if not isinstance(wardrobe_items, list):
        raise ValueError("Wardrobe items must be provided as a list.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    if len(wardrobe_items) < 2:
        return {
            "message": "Add at least two clothing items to receive recommendations.",
            "recommendations": [],
        }

    valid_items = []
    seen_ids = set()

    for item in wardrobe_items:
        if not isinstance(item, dict):
            continue

        item_id = item.get("id")

        if item_id is None or str(item_id) in seen_ids:
            continue

        if not item.get("image_path") and not item.get("image_url"):
            continue

        seen_ids.add(str(item_id))
        valid_items.append(item)

    if len(valid_items) < 2:
        return {
            "message": "At least two unique wardrobe items with images are required.",
            "recommendations": [],
        }

    candidates = generate_combinations(valid_items)

    if not candidates:
        return {
            "message": "No compatible outfit combinations found for these wardrobe categories.",
            "recommendations": [],
        }

    model, metadata = load_model_v2()
    model = model.to(DEVICE)
    model.eval()

    clip_model, tokenizer, clip_device = (
        load_recommendation_models()
    )

    item_features = {}

    for item in valid_items:
        embedding, color = embed_item(
            item,
            clip_model,
            tokenizer,
            clip_device,
        )

        item_features[str(item["id"])] = (
            embedding.cpu(),
            color.cpu(),
        )

    scored_outfits = []

    for outfit in candidates:
        embeddings = [
            item_features[str(item["id"])][0]
            for item in outfit
        ]

        colors = [
            item_features[str(item["id"])][1]
            for item in outfit
        ]

        score = score_outfit(
            outfit,
            embeddings,
            colors,
            model,
        )

        scored_outfits.append({
            "items": outfit,
            "embeddings": embeddings,
            "colors": colors,
            "score": score,
        })

    scored_outfits.sort(
        key=lambda result: result["score"],
        reverse=True,
    )

    wardrobe_key = tuple(
        sorted(str(item["id"]) for item in valid_items)
    )

    selected_outfits = select_fresh_recommendations(
        scored_outfits,
        top_k,
        wardrobe_key,
    )

    external_image_cache = {}

    for item in valid_items:
        try:
            external_image_cache[str(item["id"])] = (
                search_product_images(item)
            )
        except Exception as exc:
            print(
                f"External image search failed for item "
                f"{item.get('id')}: {exc}"
            )
            external_image_cache[str(item["id"])] = []

    recommendations = []

    for result in selected_outfits:
        items = result["items"]

        least_compatible = find_least_compatible(
            items,
            result["embeddings"],
            result["colors"],
            model,
        )

        recommendations.append({
            "items": [
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "category": item.get("category"),
                    "color": item.get("color"),
                    "description": " · ".join(
                        str(value).strip()
                        for value in (item.get("pattern"), item.get("season"))
                        if value and str(value).strip()
                    ),
                    "external_images": external_image_cache.get(
                        str(item["id"]),
                        [],
                    )[:1],
                }
                for item in items
            ],
            "compatibility_score": round(
                result["score"] * 100,
                2,
            ),
            "least_compatible_item": least_compatible,
            "styling_note": (
                "Their visual, colour and category features make a "
                f"{items[0].get('category') or 'clothing'} + "
                f"{items[1].get('category') or 'clothing'} pairing; "
                f"Outfit Transformer V2 scored it "
                f"{round(result['score'] * 100, 2)}% compatible."
            ),
        })

    return {
        "model": "ENSTYRA Outfit Compatibility V2",
        "model_epoch": metadata["epoch"],
        "recommendations": recommendations,
    }
