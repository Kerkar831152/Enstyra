
import torch
import torch.nn as nn

from functools import lru_cache
from pathlib import Path
from transformers import CLIPModel, CLIPProcessor


MODEL_NAME = "patrickjohncyh/fashion-clip"

WEIGHTS_DIR = Path(__file__).parent / "weights"
CHECKPOINT_PATH = WEIGHTS_DIR / "enstyra_fashionclip.pth"


class FashionClassifier(nn.Module):
    def __init__(self, input_dim=512, hidden_dim=256, num_classes=15):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.GELU(),
            nn.Dropout(0.25),
            nn.Linear(hidden_dim, num_classes)
        )

    def forward(self, features):
        return self.network(features)


@lru_cache(maxsize=1)
def load_fashion_model():
    """
    Load the fine-tuned ENSTYRA FashionCLIP model once.
    """

    if not CHECKPOINT_PATH.is_file():
        raise FileNotFoundError(
            f"Fine-tuned checkpoint not found: {CHECKPOINT_PATH}"
        )

    device = torch.device("cpu")

    print("Loading ENSTYRA fine-tuned FashionCLIP...")

    checkpoint = torch.load(
        CHECKPOINT_PATH,
        map_location=device,
        weights_only=True
    )

    model = CLIPModel.from_pretrained(MODEL_NAME)

    model.vision_model.load_state_dict(
        checkpoint["vision_model_state_dict"]
    )

    model.visual_projection.load_state_dict(
        checkpoint["visual_projection_state_dict"]
    )

    hidden_dim = checkpoint["classifier_hidden_dim"]
    target_classes = checkpoint["target_classes"]

    classifier = FashionClassifier(
        input_dim=checkpoint["projection_dim"],
        hidden_dim=hidden_dim,
        num_classes=len(target_classes)
    )

    classifier.load_state_dict(
        checkpoint["classifier_state_dict"]
    )

    model.to(device)
    classifier.to(device)

    model.eval()
    classifier.eval()

    processor = CLIPProcessor.from_pretrained(MODEL_NAME)

    print("ENSTYRA FashionCLIP loaded successfully!")
    print(f"Categories: {len(target_classes)}")
    print(f"Validation accuracy: {checkpoint['validation_accuracy']:.2%}")
    print(f"Validation macro F1: {checkpoint['validation_macro_f1']:.4f}")

    return model, classifier, processor, target_classes, device
