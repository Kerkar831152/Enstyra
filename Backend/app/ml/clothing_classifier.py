
import torch
import torch.nn.functional as F

from pathlib import Path
from PIL import Image

from app.ml.model_loader import load_fashion_model


def classify_clothing(image_path: str, top_k: int = 5):
    """
    Classify clothing using ENSTYRA's fine-tuned FashionCLIP.
    """

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    model, classifier, processor, target_classes, device = (
        load_fashion_model()
    )

    with Image.open(path) as source:
        image = source.convert("RGB")

    inputs = processor(
        images=image,
        return_tensors="pt"
    )

    pixel_values = inputs["pixel_values"].to(device)

    with torch.inference_mode():
        output = model.vision_model(
            pixel_values=pixel_values
        )

        features = model.visual_projection(
            output.pooler_output
        )

        features = F.normalize(
            features.float(),
            dim=-1
        )

        logits = classifier(features)

        probabilities = F.softmax(
            logits,
            dim=-1
        )[0]

    top_k = min(top_k, len(target_classes))

    values, indices = torch.topk(
        probabilities,
        k=top_k
    )

    results = [
        {
            "category": target_classes[index],
            "score": round(float(score), 4)
        }
        for score, index in zip(
            values.tolist(),
            indices.tolist()
        )
    ]

    return {
        "image": path.name,
        "predicted_category": results[0]["category"],
        "score": results[0]["score"],
        "predictions": results
    }


if __name__ == "__main__":
    import sys
    import json

    if len(sys.argv) != 2:
        print(
            'Usage: python -m app.ml.clothing_classifier "image-path"'
        )
        raise SystemExit(1)

    result = classify_clothing(sys.argv[1])

    print(json.dumps(result, indent=4))
