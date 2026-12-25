
import colorsys

import numpy as np
from skimage.color import rgb2lab, deltaE_ciede2000


COLOR_REFERENCES = {
    "Black": (0, 0, 0),
    "White": (255, 255, 255),
    "Red": (220, 30, 30),
    "Green": (0, 128, 0),
    "Blue": (0, 0, 255),
    "Navy Blue": (0, 0, 128),
    "Sky Blue": (135, 206, 235),
    "Light Blue": (173, 216, 230),
    "Gray": (128, 128, 128),
    "Beige": (245, 245, 220),
    "Brown": (139, 69, 19),
    "Yellow": (255, 255, 0),
    "Orange": (255, 165, 0),
    "Pink": (255, 192, 203),
    "Purple": (128, 0, 128),
}


def rgb_to_lab(rgb):
    rgb_array = np.array(rgb, dtype=np.float64) / 255.0
    lab = rgb2lab(rgb_array.reshape(1, 1, 3))
    return lab[0, 0]


def calculate_color_distance(rgb1, rgb2):
    lab1 = rgb_to_lab(rgb1)
    lab2 = rgb_to_lab(rgb2)

    distance = deltaE_ciede2000(
        lab1.reshape(1, 1, 3),
        lab2.reshape(1, 1, 3)
    )

    return float(distance[0, 0])


def classify_color(rgb):
    """
    Classify dark blue shades separately from neutral black.

    HSV is used first for dark colours because perceptual
    distance alone can confuse very dark blue with black.
    """

    normalized = tuple(channel / 255.0 for channel in rgb)
    hue, saturation, value = colorsys.rgb_to_hsv(*normalized)

    hue_degrees = hue * 360

    # Very dark, nearly neutral colours are black.
    if value <= 0.20 and saturation < 0.35:
        return "Black"

    # Only classify as navy when blue is distinguishable.
    if (
        190 <= hue_degrees <= 260
        and saturation >= 0.25
        and value <= 0.55
    ):
        return "Navy Blue"

    closest_color = None
    minimum_distance = float("inf")

    for color_name, reference_rgb in COLOR_REFERENCES.items():
        distance = calculate_color_distance(rgb, reference_rgb)

        if distance < minimum_distance:
            minimum_distance = distance
            closest_color = color_name

    return closest_color


if __name__ == "__main__":
    test_colors = [
        (10, 11, 15),
        (15, 25, 55),
        (25, 40, 85),
        (120, 153, 202),
        (245, 220, 180),
        (220, 40, 40),
    ]

    print("ENSTYRA - Colour Classification Tests")
    print("=" * 45)

    for rgb in test_colors:
        print(f"RGB {rgb} -> {classify_color(rgb)}")
