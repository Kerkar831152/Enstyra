
from functools import lru_cache

import torch
from transformers import CLIPModel, CLIPTokenizerFast


ENCODER_NAME = "patrickjohncyh/fashion-clip"
ENCODER_REVISION = "7e3ba62ce16b379a1ab479346b66f192e76f51b7"

DEVICE = torch.device("cpu")


@lru_cache(maxsize=1)
def load_recommendation_models():
    print("Loading ENSTYRA FashionCLIP encoder...")

    clip_model = CLIPModel.from_pretrained(
        ENCODER_NAME,
        revision=ENCODER_REVISION,
    )

    tokenizer = CLIPTokenizerFast.from_pretrained(
        ENCODER_NAME,
        revision=ENCODER_REVISION,
    )

    clip_model.to(DEVICE)
    clip_model.eval()

    print("FashionCLIP loaded successfully.")

    return clip_model, tokenizer, DEVICE
