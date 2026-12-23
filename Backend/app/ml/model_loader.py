
import torch
from functools import lru_cache
from transformers import CLIPModel, CLIPProcessor


MODEL_NAME = "patrickjohncyh/fashion-clip"


@lru_cache(maxsize=1)
def load_fashion_model():
    """
    Load FashionCLIP once and reuse it across requests.
    """

    device = torch.device("cpu")

    print("Loading ENSTYRA FashionCLIP...")

    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model = CLIPModel.from_pretrained(MODEL_NAME)

    model.to(device)
    model.eval()

    print("FashionCLIP loaded successfully!")

    return model, processor, device
