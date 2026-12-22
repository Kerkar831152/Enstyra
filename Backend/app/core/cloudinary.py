
import cloudinary
import cloudinary.utils

from app.core.config import settings


cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET,
    secure=True
)


def generate_upload_signature(user_id: int):
    folder = f"enstyra/users/{user_id}/wardrobe"

    params = {
        "timestamp": __import__("time").time_ns() // 1_000_000_000,
        "folder": folder
    }

    signature = cloudinary.utils.api_sign_request(
        params,
        settings.CLOUDINARY_API_SECRET
    )

    return {
        "signature": signature,
        "timestamp": params["timestamp"],
        "folder": folder,
        "api_key": settings.CLOUDINARY_API_KEY,
        "cloud_name": settings.CLOUDINARY_CLOUD_NAME,
        "upload_url": (
            f"https://api.cloudinary.com/v1_1/"
            f"{settings.CLOUDINARY_CLOUD_NAME}/image/upload"
        )
    }
