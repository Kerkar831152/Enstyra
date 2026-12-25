from PIL import Image
from functools import lru_cache

import torch
import torch.nn.functional as F

from transformers import (
    AutoImageProcessor,
    SegformerForSemanticSegmentation
)


MODEL_NAME = "mattmdjaga/segformer_b0_clothes"


@lru_cache(maxsize=1)
def load_human_parser():
    print("Loading ENSTYRA human parsing model...")

    processor = AutoImageProcessor.from_pretrained(MODEL_NAME)

    model = SegformerForSemanticSegmentation.from_pretrained(
        MODEL_NAME
    )

    model.to(torch.device("cpu"))
    model.eval()

    print("Human parsing model loaded successfully!")

    return model, processor


def parse_clothing(image):
    model, processor = load_human_parser()

    original_width, original_height = image.size

    # Resize large images to reduce CPU memory usage.
    inference_image = image.copy()
    inference_image.thumbnail((768, 768))

    inputs = processor(
        images=inference_image,
        return_tensors="pt"
    )

    with torch.inference_mode():
        outputs = model(**inputs)

    logits = F.interpolate(
        outputs.logits,
        size=(inference_image.height, inference_image.width),
        mode="bilinear",
        align_corners=False
    )

    predictions = logits.argmax(dim=1)[0].byte().cpu().numpy()

    # Restore the segmentation map to original image dimensions.
    prediction_image = Image.fromarray(predictions)

    prediction_image = prediction_image.resize(
        (original_width, original_height),
        Image.Resampling.NEAREST
    )

    return prediction_image
