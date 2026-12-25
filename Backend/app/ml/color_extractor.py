
import math

from PIL import Image


def extract_dominant_colors(
    image_path: str,
    number_of_colors: int = 5,
    mask: Image.Image | None = None
):
    image = Image.open(image_path).convert("RGB")
    image.thumbnail((300, 300))

    if mask is not None:
        mask = mask.convert("L").resize(
            image.size,
            Image.Resampling.LANCZOS
        )

        image_pixels = list(image.getdata())
        mask_pixels = list(mask.getdata())

        garment_pixels = [
            pixel
            for pixel, alpha in zip(image_pixels, mask_pixels)
            if alpha >= 128
        ]

        if not garment_pixels:
            raise ValueError(
                "Segmentation mask contains no garment pixels."
            )

        width = min(300, len(garment_pixels))
        height = math.ceil(len(garment_pixels) / width)

        pixel_image = Image.new("RGB", (width, height))

        padding = width * height - len(garment_pixels)

        pixel_image.putdata(
            garment_pixels + [garment_pixels[0]] * padding
        )

        image = pixel_image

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

    for count, palette_index in sorted(color_counts, reverse=True):
        index = palette_index * 3
        rgb = tuple(palette[index:index + 3])

        results.append({
            "rgb": rgb,
            "hex": "#{:02X}{:02X}{:02X}".format(*rgb),
            "percentage": round(
                (count / total_pixels) * 100, 2
            )
        })

    return results
