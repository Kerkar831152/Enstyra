
import json
from functools import lru_cache
from pathlib import Path

import torch
from safetensors.torch import load_file
from transformers import CLIPModel, CLIPTokenizerFast

from fitcheck.model import OutfitTransformer


BASE_DIR = Path(__file__).resolve().parents[1]
WEIGHTS_DIR = BASE_DIR / "weights" / "fitcheck"
CONFIG_PATH = WEIGHTS_DIR / "config.json"
CHECKPOINT_PATH = WEIGHTS_DIR / "model.safetensors"

ENCODER_NAME = "patrickjohncyh/fashion-clip"
ENCODER_REVISION = "7e3ba62ce16b379a1ab479346b66f192e76f51b7"

DEVICE = torch.device("cpu")


@lru_cache(maxsize=1)
def load_recommendation_models():
    if not CONFIG_PATH.is_file():
        raise FileNotFoundError(f"Missing config: {CONFIG_PATH}")

    if not CHECKPOINT_PATH.is_file():
        raise FileNotFoundError(f"Missing weights: {CHECKPOINT_PATH}")

    print("Loading FitCheck recommendation models...")

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = json.load(file)

    # Only pass parameters accepted by OutfitTransformer.__init__.
    model_config = {
        key: config[key]
        for key in (
            "in_dim",
            "d_model",
            "n_heads",
            "n_layers",
            "d_ff",
            "dropout",
            "input_norm",
        )
    }

    compatibility_model = OutfitTransformer(**model_config)

    state_dict = load_file(
        str(CHECKPOINT_PATH),
        device="cpu"
    )

    compatibility_model.load_state_dict(
        state_dict,
        strict=True
    )

    compatibility_model.to(DEVICE)
    compatibility_model.eval()

    print("Loading original FashionCLIP encoder...")

    clip_model = CLIPModel.from_pretrained(
        ENCODER_NAME,
        revision=ENCODER_REVISION
    )

    tokenizer = CLIPTokenizerFast.from_pretrained(
        ENCODER_NAME,
        revision=ENCODER_REVISION
    )

    clip_model.to(DEVICE)
    clip_model.eval()

    print("Recommendation models loaded successfully!")

    return (
        compatibility_model,
        clip_model,
        tokenizer,
        DEVICE,
        config
    )
