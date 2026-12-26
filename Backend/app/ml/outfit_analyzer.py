
import sys
from pathlib import Path
from collections import defaultdict

import numpy as np
from PIL import Image

from app.ml.human_parser import parse_clothing
from app.ml.color_extractor import extract_dominant_colors
from app.ml.color_classifier import classify_color


GARMENT_CLASSES = {
    "Upper clothes": 4,
    "Skirt": 5,
    "Pants": 6,
    "Dress": 7,
    "Belt": 8,
    "Bag": 16,
    "Scarf": 17,
}

MIN_GARMENT_AREA_PERCENT = 0.15


def aggregate_colors(extracted_colors):
    """Combine colour clusters with the same classified name."""

    groups = defaultdict(list)

    for color in extracted_colors:
        color_name = classify_color(color["rgb"])
        groups[color_name].append(color)

    aggregated = []

    for color_name, colors in groups.items():
        total_percentage = sum(
            color["percentage"] for color in colors
        )

        if total_percentage <= 0:
            continue

        weighted_rgb = []

        for channel in range(3):
            average = sum(
                color["rgb"][channel] * color["percentage"]
                for color in colors
            ) / total_percentage

            weighted_rgb.append(
                max(0, min(255, round(average)))
            )

        rgb = tuple(weighted_rgb)

        aggregated.append({
            "name": color_name,
            "rgb": rgb,
            "hex": "#{:02X}{:02X}{:02X}".format(*rgb),
            "percentage": total_percentage
        })

    aggregated.sort(
        key=lambda color: color["percentage"],
        reverse=True
    )

    if aggregated:
        for color in aggregated:
            color["percentage"] = round(
                color["percentage"], 2
            )

        difference = round(
            100.0 - sum(
                color["percentage"] for color in aggregated
            ),
            2
        )

        aggregated[0]["percentage"] = round(
            aggregated[0]["percentage"] + difference,
            2
        )

    return aggregated


def analyze_outfit(image_path: str, verbose: bool = False):
    """
    Analyse a worn outfit and return detected garments and colours.

    verbose=True prints progress for command-line testing.
    verbose=False keeps API usage quiet.
    """

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    with Image.open(path) as source:
        image = source.convert("RGB")

    if verbose:
        print("ENSTYRA - Outfit Analysis")
        print("=" * 45)
        print("\nIdentifying individual garments...")

    predictions = np.array(parse_clothing(image))

    total_pixels = predictions.size
    garment_results = []

    for garment_name, class_id in GARMENT_CLASSES.items():
        mask_array = (
            predictions == class_id
        ).astype(np.uint8) * 255

        pixel_count = int(np.count_nonzero(mask_array))

        if pixel_count == 0:
            continue

        area_percentage = (
            pixel_count / total_pixels
        ) * 100

        if area_percentage < MIN_GARMENT_AREA_PERCENT:
            continue

        if verbose:
            print(f"\nAnalysing {garment_name}...")

        mask = Image.fromarray(mask_array)

        extracted_colors = extract_dominant_colors(
            str(path),
            number_of_colors=5,
            mask=mask
        )

        classified_colors = aggregate_colors(extracted_colors)

        garment_results.append({
            "name": garment_name,
            "area_percentage": round(area_percentage, 2),
            "dominant_colors": classified_colors
        })

    return {
        "image": path.name,
        "garments_detected": len(garment_results),
        "garments": garment_results
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            'Usage: python -m app.ml.outfit_analyzer "image-path"'
        )
        sys.exit(1)

    analysis = analyze_outfit(sys.argv[1], verbose=True)

    print("\n\nENSTYRA - OUTFIT ANALYSIS RESULTS")
    print("=" * 45)

    print(f"Image: {analysis['image']}")
    print(f"Garments detected: {analysis['garments_detected']}")

    for garment in analysis["garments"]:
        print(f"\n{garment['name'].upper()}")
        print(f"Area of image: {garment['area_percentage']}%")

        for color in garment["dominant_colors"]:
            print(
                f"  {color['name']} | {color['hex']} | "
                f"{color['percentage']}%"
            )
