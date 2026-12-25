
import numpy as np
from skimage.color import rgb2lab, deltaE_ciede2000


COLOR_REFERENCES = {
    "Black": (0, 0, 0),
    "White": (255, 255, 255),
    "Red": (255, 0, 0),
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
    """
    Convert an RGB colour into CIELAB colour space.
    RGB values must be between 0 and 255.
    """

    rgb_array = np.array(rgb, dtype=np.float64) / 255.0

    lab = rgb2lab(rgb_array.reshape(1, 1, 3))

    return lab[0, 0]


def calculate_color_distance(rgb1, rgb2):
    """
    Calculate perceptual colour difference using CIEDE2000.
    """

    lab1 = rgb_to_lab(rgb1)
    lab2 = rgb_to_lab(rgb2)

    distance = deltaE_ciede2000(
        lab1.reshape(1, 1, 3),
        lab2.reshape(1, 1, 3)
    )

    return float(distance[0, 0])


def classify_color(rgb):
    """
    Find the closest perceptual colour reference.
    """

    closest_color = None
    minimum_distance = float("inf")

    for color_name, reference_rgb in COLOR_REFERENCES.items():

        distance = calculate_color_distance(
            rgb,
            reference_rgb
        )

        if distance < minimum_distance:
            minimum_distance = distance
            closest_color = color_name

    return closest_color


if __name__ == "__main__":

    test_colors = [
        (120, 153, 202),
        (0, 0, 0),
        (255, 255, 255),
        (245, 220, 180),
        (220, 40, 40),
    ]

    print("\nENSTYRA - CIELAB Colour Classification")
    print("=" * 45)

    for rgb in test_colors:
        result = classify_color(rgb)

        print(f"RGB {rgb} -> {result}")
