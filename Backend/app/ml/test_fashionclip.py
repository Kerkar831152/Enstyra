
import sys
from pathlib import Path

import torch
from PIL import Image

from app.ml.model_loader import load_fashion_model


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


def classify_clothing(image_path: str):
    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    # Load the image and ensure it has three colour channels.
    image = Image.open(path).convert("RGB")

    # Load our pretrained FashionCLIP model.
    model, processor, device = load_fashion_model()

    # Prepare image and candidate text descriptions.
    inputs = processor(
        text=CANDIDATE_CATEGORIES,
        images=image,
        return_tensors="pt",
        padding=True
    )

    # Move inputs to the same device as the model.
    inputs = {key: value.to(device) for key, value in inputs.items()}

    # Run inference without calculating gradients.
    with torch.inference_mode():
        outputs = model(**inputs)

    # Convert similarity scores into relative ranking scores.
    probabilities = outputs.logits_per_image.softmax(dim=1)[0]

    results = sorted(
        zip(CANDIDATE_CATEGORIES, probabilities.tolist()),
        key=lambda item: item[1],
        reverse=True
    )

    print("\nENSTYRA - FashionCLIP Classification")
    print("=" * 45)
    print(f"Image: {path.name}")
    print(f"Device: {device}")
    print("\nTop predictions:")

    for description, score in results[:5]:
        print(f"{description:<38} {score:.4f}")

    return results


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            'Usage: python -m app.ml.test_fashionclip "path-to-image"'
        )
        sys.exit(1)

    classify_clothing(sys.argv[1])
