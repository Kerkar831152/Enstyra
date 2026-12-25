
from functools import lru_cache

from PIL import Image
from rembg import new_session, remove


@lru_cache(maxsize=1)
def load_segmentation_model():
    print("Loading ENSTYRA U2Net segmentation model...")
    return new_session("u2net")


def generate_clothing_mask(image: Image.Image) -> Image.Image:
    session = load_segmentation_model()

    mask = remove(
        image.convert("RGB"),
        session=session,
        only_mask=True
    )

    return mask.convert("L")
