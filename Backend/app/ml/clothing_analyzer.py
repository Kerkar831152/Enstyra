
import sys
from pathlib import Path

import torch
from PIL import Image

from app.ml.model_loader import load_fashion_model
from app.ml.segmentation import generate_clothing_mask
from app.ml.color_extractor import extract_dominant_colors
from app.ml.color_classifier import classify_color


CANDIDATE_CATEGORIES = [
    "a photograph of a t-shirt",
    "a photograph of a shirt",
    "a photograph of a denim jacket",
    "a photograph of a hoodie",
    "a photograph of a sweater",
    "a photograph of a pair of jeans",
    "a photograph of trousers",
    "a photograph of a skirt",
    "a photograph of a dress",
    "a photograph of a pair of shorts",
    "a photograph of a pair of shoes",
    "a photograph of a handbag",
]


def analyze_clothing(image_path: str):

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    image = Image.open(path).convert("RGB")

    # 1. Load FashionCLIP.
    model, processor, device = load_fashion_model()

    # 2. Prepare image and category descriptions.
    inputs = processor(
        text=CANDIDATE_CATEGORIES,
        images=image,
        return_tensors="pt",
        padding=True
    )

    inputs = {
        key: value.to(device)
        for key, value in inputs.items()
    }

    # 3. Run FashionCLIP inference.
    with torch.inference_mode():
        outputs = model(**inputs)

    scores = outputs.logits_per_image.softmax(dim=1)[0]

    ranked_categories = sorted(
        zip(CANDIDATE_CATEGORIES, scores.tolist()),
        key=lambda item: item[1],
        reverse=True
    )

    # 4. Generate garment foreground mask.
    print("\nGenerating clothing segmentation mask...")
    clothing_mask = generate_clothing_mask(image)

    # 5. Extract colours only from segmented pixels.
    print("Extracting garment colours...")

    extracted_colors = extract_dominant_colors(
        str(path),
        number_of_colors=5,
        mask=clothing_mask
    )

    # 6. Classify extracted colours.
    classified_colors = []

    for color in extracted_colors:
        color_name = classify_color(color["rgb"])

        classified_colors.append({
            "name": color_name,
            "rgb": color["rgb"],
            "hex": color["hex"],
            "percentage": color["percentage"]
        })

    # 7. Build analysis result.
    result = {
        "image": path.name,
        "category": {
            "name": ranked_categories[0][0],
            "score": round(ranked_categories[0][1], 4)
        },
        "category_alternatives": [
            {
                "name": name,
                "score": round(score, 4)
            }
            for name, score in ranked_categories[1:4]
        ],
        "dominant_colors": classified_colors
    }

    return result


if __name__ == "__main__":

    if len(sys.argv) != 2:
        print(
            'Usage: python -m app.ml.clothing_analyzer "image-path"'
        )
        sys.exit(1)

    analysis = analyze_clothing(sys.argv[1])

    print("\nENSTYRA - Complete Clothing Analysis")
    print("=" * 45)

    print("\nCATEGORY:")
    print(analysis["category"])

    print("\nALTERNATIVE CATEGORIES:")
    for item in analysis["category_alternatives"]:
        print(item)

    print("\nDOMINANT COLOURS:")
    for color in analysis["dominant_colors"]:
        print(
            f'{color["name"]} | {color["hex"]} | '
            f'{color["percentage"]}%'
        )
