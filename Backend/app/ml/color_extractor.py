
from PIL import Image


def extract_dominant_colors(image_path: str, number_of_colors: int = 5):
    """
    Extract dominant colours from a clothing image.
    """

    image = Image.open(image_path).convert("RGB")

    # Reduce image dimensions to make processing faster.
    image.thumbnail((300, 300))

    # Reduce the image to a limited colour palette.
    quantized = image.quantize(
        colors=number_of_colors,
        method=Image.Quantize.MEDIANCUT
    )

    palette = quantized.getpalette()
    color_counts = quantized.getcolors()

    if not color_counts:
        return []

    total_pixels = sum(count for count, _ in color_counts)

    results = []

    for count, palette_index in sorted(
        color_counts,
        reverse=True
    ):

        index = palette_index * 3

        rgb = tuple(palette[index:index + 3])

        percentage = (count / total_pixels) * 100

        results.append({
            "rgb": rgb,
            "hex": "#{:02X}{:02X}{:02X}".format(*rgb),
            "percentage": round(percentage, 2)
        })

    return results


if __name__ == "__main__":
    image_path = r"C:\Users\Vithal Kerkar\OneDrive\Desktop\blue.webp"

    colors = extract_dominant_colors(image_path)

    print("\nENSTYRA - Dominant Colour Extraction")
    print("=" * 45)

    for color in colors:
        print(
            f"{color['hex']} | "
            f"RGB: {color['rgb']} | "
            f"Coverage: {color['percentage']}%"
        )
