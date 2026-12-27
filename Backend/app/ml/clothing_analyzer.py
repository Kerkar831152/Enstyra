
import sys
from pathlib import Path

from PIL import Image

from app.ml.clothing_classifier import classify_clothing
from app.ml.segmentation import generate_clothing_mask
from app.ml.color_extractor import extract_dominant_colors
from app.ml.outfit_analyzer import aggregate_colors


def analyze_clothing(image_path: str):
    """
    Analyse a single clothing item using fine-tuned FashionCLIP,
    U2Net segmentation and garment colour extraction.
    """

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    with Image.open(path) as source:
        image = source.convert("RGB")

    # 1. Classify the garment.
    print("\nClassifying garment...")

    classification = classify_clothing(
        str(path),
        top_k=5
    )

    # 2. Generate garment foreground mask.
    print("Generating clothing segmentation mask...")

    clothing_mask = generate_clothing_mask(image)

    # 3. Extract colours from garment pixels only.
    print("Extracting garment colours...")

    extracted_colors = extract_dominant_colors(
        str(path),
        number_of_colors=5,
        mask=clothing_mask
    )

    # 4. Merge similar colour clusters.
    classified_colors = aggregate_colors(extracted_colors)

    # 5. Build final analysis.
    predictions = classification["predictions"]

    return {
        "image": path.name,
        "category": {
            "name": classification["predicted_category"],
            "score": classification["score"]
        },
        "category_alternatives": [
            {
                "name": item["category"],
                "score": item["score"]
            }
            for item in predictions[1:4]
        ],
        "dominant_colors": classified_colors
    }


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
