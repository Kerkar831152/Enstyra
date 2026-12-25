
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from app.ml.human_parser import parse_clothing


GARMENT_CLASSES = {
    "upper_clothes": 4,
    "skirt": 5,
    "pants": 6,
    "dress": 7,
    "belt": 8,
    "left_shoe": 9,
    "right_shoe": 10,
    "bag": 16,
    "scarf": 17
}


def test_human_parsing(image_path):

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    image = Image.open(path).convert("RGB")

    print("ENSTYRA - Individual Garment Segmentation")
    print("=" * 45)

    predictions = np.array(parse_clothing(image))

    for garment_name, class_id in GARMENT_CLASSES.items():

        mask_array = (
            predictions == class_id
        ).astype(np.uint8) * 255

        if not np.any(mask_array):
            continue

        mask = Image.fromarray(mask_array)

        # Extract the garment against a transparent background.
        garment = image.convert("RGBA")
        garment.putalpha(mask)

        mask_path = path.with_name(
            f"{path.stem}_{garment_name}_mask.png"
        )

        garment_path = path.with_name(
            f"{path.stem}_{garment_name}.png"
        )

        mask.save(mask_path)
        garment.save(garment_path)

        percentage = (
            np.count_nonzero(mask_array)
            / predictions.size
        ) * 100

        print(
            f"{garment_name}: {percentage:.2f}%"
        )

        print(f"  Mask: {mask_path}")
        print(f"  Garment: {garment_path}")

    print("\nIndividual garment segmentation complete!")


if __name__ == "__main__":

    if len(sys.argv) != 2:
        print(
            'Usage: python -m app.ml.test_human_parsing "image-path"'
        )
        sys.exit(1)

    test_human_parsing(sys.argv[1])
