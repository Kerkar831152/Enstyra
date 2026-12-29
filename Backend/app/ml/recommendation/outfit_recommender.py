
from itertools import product
from io import BytesIO
import random
from threading import Lock
from urllib.request import Request, urlopen
from urllib.parse import urlparse

import numpy as np
import torch
import torch.nn.functional as F

from PIL import Image, UnidentifiedImageError

from fitcheck.embed import PREPROCESS, to_rgb
from fitcheck.model import CATEGORY_INDEX

from app.ml.recommendation.model_v2_loader import load_model_v2
from app.ml.recommendation.model_loader import load_recommendation_models
from app.ml.recommendation.product_image_search import search_product_images


DEVICE = torch.device("cpu")
MAX_IMAGE_SIZE = 10 * 1024 * 1024
MAX_CANDIDATES = 200

_previous_recommendations = {}
_recommendation_lock = Lock()


CATEGORY_MAP = {
    "tshirt": "tops",
    "tshirts": "tops",
    "shirt": "tops",
    "shirts": "tops",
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


def map_category(category):
    normalized = str(category or "").strip().lower()
    return CATEGORY_MAP.get(normalized, "unknown")


def build_description(item):
    parts = [
        item.get("name"),
        item.get("color"),
        item.get("pattern"),
        item.get("season"),
        item.get("category"),
    ]

    return " ".join(
        str(part).strip()
        for part in parts
        if part and str(part).strip()
    )


def load_item_image(item):
    image_path = item.get("image_path")
    image_url = item.get("image_url")

    if image_path:
        try:
            with Image.open(image_path) as image:
                return to_rgb(image.copy())
        except (OSError, UnidentifiedImageError) as exc:
            raise ValueError(
                f"Could not load image for item {item.get('id')}"
            ) from exc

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


def select_fresh_recommendations(scored_outfits, top_k, wardrobe_key):
    if not scored_outfits:
        return []

    pool_size = min(
        len(scored_outfits),
        max(top_k * 5, top_k),
    )

    pool = scored_outfits[:pool_size]

    def signature(outfits):
        return tuple(
            tuple(sorted(str(item["id"]) for item in outfit["items"]))
            for outfit in outfits
        )

    with _recommendation_lock:
        previous = _previous_recommendations.get(wardrobe_key)

        if len(pool) <= top_k:
            selected = pool[:top_k]
        else:
            selected = random.sample(pool, top_k)

            if signature(selected) == previous:
                alternatives = [
                    outfit
                    for outfit in pool
                    if signature([outfit]) not in previous
                ]

                if alternatives:
                    selected = random.sample(
                        alternatives,
                        min(top_k, len(alternatives)),
                    )

        selected.sort(
            key=lambda result: result["score"],
            reverse=True,
        )

        _previous_recommendations[wardrobe_key] = signature(selected)

    return selected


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
                    "image_url": item.get("image_url"),
                    "external_images": external_image_cache.get(
                        str(item["id"]),
                        [],
                    ),
                }
                for item in items
            ],
            "compatibility_score": round(
                result["score"] * 100,
                2,
            ),
            "least_compatible_item": least_compatible,
        })

    return {
        "model": "ENSTYRA Outfit Compatibility V2",
        "model_epoch": metadata["epoch"],
        "recommendations": recommendations,
    }
