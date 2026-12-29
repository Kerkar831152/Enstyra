import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch

from app.ml.recommendation.model_v2 import EnstyraModelV2


BASE_DIR = Path(__file__).resolve().parents[3]
CHECKPOINT_PATH = BASE_DIR / "model_export" / "enstyra_model_v2.pth"


@lru_cache(maxsize=1)
def load_model_v2():
    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(f"V2 checkpoint not found: {CHECKPOINT_PATH}")

    with torch.serialization.safe_globals([
        np._core.multiarray.scalar,
        np.dtype,
        np.dtypes.Float64DType,
    ]):
        checkpoint = torch.load(
            CHECKPOINT_PATH,
            map_location="cpu",
            weights_only=True,
        )

    model = EnstyraModelV2()

    model.load_state_dict(
        checkpoint["model_state_dict"],
        strict=True,
    )

    model.eval()

    metadata = {
        "epoch": checkpoint.get("epoch"),
        "best_pr_auc": checkpoint.get("best_pr_auc"),
        "iqon_metrics": checkpoint.get("iqon_metrics", {}),
        "polyvore_metrics": checkpoint.get("polyvore_metrics", {}),
        "config": checkpoint.get("config", {}),
    }

    return model, metadata

