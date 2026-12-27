
from itertools import product
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from io import BytesIO

import torch
import torch.nn.functional as F

from PIL import Image, UnidentifiedImageError

from fitcheck.embed import PREPROCESS, to_rgb
from fitcheck.model import CATEGORY_INDEX

from app.ml.recommendation.model_loader import load_recommendation_models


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


def map_category(category: str) -> str:
    key = category.strip().lower()

    if key in CATEGORY_MAP:
        return CATEGORY_MAP[key]

    return "unknown"


def build_description(item: dict) -> str:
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


def load_item_image(item: dict) -> Image.Image:
    image_path = item.get("image_path")
    image_url = item.get("image_url")

    if image_path:
        with Image.open(image_path) as image:
            return to_rgb(image.copy())

    if not image_url:
        raise ValueError(
            f"No image available for wardrobe item: {item.get('name')}"
        )

    parsed_url = urlparse(image_url)

    if parsed_url.scheme != "https" or parsed_url.hostname != "res.cloudinary.com":
        raise ValueError("Only trusted Cloudinary image URLs are supported.")

    request = Request(
        image_url,
        headers={"User-Agent": "ENSTYRA/1.0"}
    )

    with urlopen(request, timeout=20) as response:
        image_bytes = response.read(10 * 1024 * 1024 + 1)

    if len(image_bytes) > 10 * 1024 * 1024:
        raise ValueError("Wardrobe image exceeds the 10 MB limit.")

    try:
        with Image.open(BytesIO(image_bytes)) as image:
            return to_rgb(image.copy())
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Invalid wardrobe image.") from exc


@torch.inference_mode()
def embed_item(item: dict, clip_model, tokenizer, device):
    image = load_item_image(item)

    pixels = PREPROCESS(image).unsqueeze(0).to(device)

    image_output = clip_model.get_image_features(
        pixel_values=pixels
    )

    image_features = (
        image_output
        if isinstance(image_output, torch.Tensor)
        else image_output.pooler_output
    )

    description = build_description(item)

    tokens = tokenizer(
        [description],
        padding=True,
        truncation=True,
        max_length=77,
        return_tensors="pt"
    ).to(device)

    text_output = clip_model.get_text_features(**tokens)

    text_features = (
        text_output
        if isinstance(text_output, torch.Tensor)
        else text_output.pooler_output
    )

    image_features = F.normalize(image_features.float(), dim=-1)
    text_features = F.normalize(text_features.float(), dim=-1)

    features = torch.cat(
        [image_features, text_features],
        dim=-1
    )

    category = map_category(item.get("category", ""))

    return (
        features.squeeze(0),
        CATEGORY_INDEX[category],
        category
    )


@torch.inference_mode()
def score_outfit(items, embeddings, model, device):
    features = torch.stack(embeddings).unsqueeze(0).to(device)

    categories = torch.tensor(
        [[CATEGORY_INDEX[map_category(item.get("category", ""))]
          for item in items]],
        dtype=torch.long,
        device=device
    )

    mask = torch.ones_like(categories, dtype=torch.bool)

    logits = model(features, categories, mask)

    return torch.sigmoid(logits).item()


@torch.inference_mode()
def find_least_compatible(items, embeddings, model, device):
    if len(items) < 3:
        return None

    full_score = score_outfit(items, embeddings, model, device)

    gains = []

    for index in range(len(items)):
        remaining_items = [
            item for i, item in enumerate(items) if i != index
        ]

        remaining_embeddings = [
            embedding
            for i, embedding in enumerate(embeddings)
            if i != index
        ]

        reduced_score = score_outfit(
            remaining_items,
            remaining_embeddings,
            model,
            device
        )

        gains.append(reduced_score - full_score)

    worst_index = max(range(len(gains)), key=gains.__getitem__)

    return {
        "item_id": items[worst_index].get("id"),
        "name": items[worst_index].get("name"),
        "score_improvement_if_removed": round(
            gains[worst_index] * 100, 2
        )
    }


def generate_combinations(items, max_candidates=200):
    tops = []
    bottoms = []
    all_body = []
    shoes = []
    outerwear = []

    for item in items:
        category = map_category(item.get("category", ""))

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

    # Top + bottom combinations.
    for top, bottom in product(tops, bottoms):
        candidates.append([top, bottom])

        for shoe in shoes:
            candidates.append([top, bottom, shoe])

        for jacket in outerwear:
            candidates.append([top, bottom, jacket])

            for shoe in shoes:
                candidates.append([top, bottom, jacket, shoe])

    # Layering combinations can still be useful without a saved bottom.
    for top, jacket in product(tops, outerwear):
        candidates.append([top, jacket])

        for shoe in shoes:
            candidates.append([top, jacket, shoe])

    # One-piece outfits.
    for garment in all_body:
        candidates.append([garment])

        for shoe in shoes:
            candidates.append([garment, shoe])

        for jacket in outerwear:
            candidates.append([garment, jacket])

            for shoe in shoes:
                candidates.append([garment, jacket, shoe])

    # Remove outfits with fewer than two items and limit workload.
    return [
        outfit
        for outfit in candidates
        if len(outfit) >= 2
    ][:max_candidates]


def recommend_outfits(wardrobe_items, top_k=5):
    if len(wardrobe_items) < 2:
        return {
            "message": "Add at least two clothing items to receive recommendations.",
            "recommendations": []
        }

    candidates = generate_combinations(wardrobe_items)

    if not candidates:
        return {
            "message": (
                "No compatible outfits can be made from the saved categories. "
                "Check or update item categories in your wardrobe; try a top "
                "with a bottom or outerwear, or a dress with shoes or outerwear."
            ),
            "recommendations": []
        }

    model, clip_model, tokenizer, device, config = (
        load_recommendation_models()
    )

    item_embeddings = {}

    for item in wardrobe_items:
        features, category_id, category = embed_item(
            item,
            clip_model,
            tokenizer,
            device
        )

        item_embeddings[item["id"]] = (
            features,
            category_id,
            category
        )

    scored_outfits = []

    for outfit in candidates:
        embeddings = [
            item_embeddings[item["id"]][0]
            for item in outfit
        ]

        score = score_outfit(
            outfit,
            embeddings,
            model,
            device
        )

        scored_outfits.append({
            "items": outfit,
            "embeddings": embeddings,
            "score": score
        })

    scored_outfits.sort(
        key=lambda result: result["score"],
        reverse=True
    )

    recommendations = []

    for result in scored_outfits[:top_k]:
        items = result["items"]
        embeddings = result["embeddings"]

        least_compatible = find_least_compatible(
            items,
            embeddings,
            model,
            device
        )

        recommendations.append({
            "items": [
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "category": item.get("category"),
                    "color": item.get("color"),
                    "image_url": item.get("image_url")
                }
                for item in items
            ],
            "compatibility_score": round(
                result["score"] * 100, 2
            ),
            "least_compatible_item": least_compatible
        })

    return {
        "model": "FitCheck Outfit Transformer",
        "recommendations": recommendations
    }
