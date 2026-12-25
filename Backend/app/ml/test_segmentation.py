
from pathlib import Path

from PIL import Image
from rembg import new_session, remove


def test_segmentation(image_path: str):
    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    print("ENSTYRA - Clothing Segmentation Test")
    print("=" * 45)

    print("Loading U2Net segmentation model...")
    session = new_session("u2net")

    print("Reading image...")
    image = Image.open(image_path).convert("RGB")

    print(f"Original image size: {image.size}")

    print("Removing background...")
    segmented = remove(image, session=session).convert("RGBA")

    # Extract the transparency mask.
    mask = segmented.getchannel("A")

    # Save the transparent clothing image.
    output_path = image_path.with_name(
        f"{image_path.stem}_segmented.png"
    )
    segmented.save(output_path)

    # Save the grayscale segmentation mask.
    mask_path = image_path.with_name(
        f"{image_path.stem}_mask.png"
    )
    mask.save(mask_path)

    # Create a white-background preview.
    preview = Image.new("RGB", segmented.size, "white")
    preview.paste(segmented, mask=mask)

    preview_path = image_path.with_name(
        f"{image_path.stem}_preview.png"
    )
    preview.save(preview_path)

    print("\nSEGMENTATION COMPLETE")
    print(f"Transparent image: {output_path}")
    print(f"Mask:              {mask_path}")
    print(f"White preview:     {preview_path}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python -m app.ml.test_segmentation <image_path>")
        raise SystemExit(1)

    test_segmentation(sys.argv[1])
