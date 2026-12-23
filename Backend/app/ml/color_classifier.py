
import math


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


def calculate_color_distance(rgb1, rgb2):
    """
    Calculate Euclidean distance between two RGB colours.
    """

    return math.sqrt(
        sum((a - b) ** 2 for a, b in zip(rgb1, rgb2))
    )


def classify_color(rgb):
    """
    Find the closest reference colour for an RGB value.
    """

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
        (120, 153, 202),
        (0, 0, 0),
        (255, 255, 255),
        (245, 220, 180),
        (220, 40, 40),
    ]

    print("\nENSTYRA - Colour Classification")
    print("=" * 40)

    for rgb in test_colors:
        result = classify_color(rgb)

        print(f"RGB {rgb} -> {result}")
