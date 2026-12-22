
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

import cloudinary.api

from app.api.routes.deps import get_current_user
from app.core.database import get_db
from app.core.cloudinary import generate_upload_signature
from app.models.user import User
from app.models.clothing_item import ClothingItem
from app.schemas.clothing_item import (
    ClothingItemCreate,
    ClothingItemUpdate,
    ClothingItemResponse
)


router = APIRouter(
    prefix="/clothing",
    tags=["Clothing"]
)


class CloudinaryImageAssociation(BaseModel):
    public_id: str


@router.post(
    "",
    response_model=ClothingItemResponse,
    status_code=status.HTTP_201_CREATED
)
def create_clothing_item(
    item_data: ClothingItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    new_item = ClothingItem(
        name=item_data.name,
        category=item_data.category,
        color=item_data.color,
        pattern=item_data.pattern,
        season=item_data.season,
        user_id=current_user.id
    )

    db.add(new_item)
    db.commit()
    db.refresh(new_item)

    return new_item


@router.get(
    "",
    response_model=list[ClothingItemResponse]
)
def get_my_clothing_items(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    items = db.scalars(
        select(ClothingItem)
        .where(ClothingItem.user_id == current_user.id)
        .order_by(ClothingItem.id)
    ).all()

    return items


@router.get(
    "/{item_id}",
    response_model=ClothingItemResponse
)
def get_clothing_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    item = db.scalar(
        select(ClothingItem).where(
            ClothingItem.id == item_id,
            ClothingItem.user_id == current_user.id
        )
    )

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found"
        )

    return item


@router.put(
    "/{item_id}",
    response_model=ClothingItemResponse
)
def update_clothing_item(
    item_id: int,
    item_data: ClothingItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    item = db.scalar(
        select(ClothingItem).where(
            ClothingItem.id == item_id,
            ClothingItem.user_id == current_user.id
        )
    )

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found"
        )

    item.name = item_data.name
    item.category = item_data.category
    item.color = item_data.color
    item.pattern = item_data.pattern
    item.season = item_data.season

    db.commit()
    db.refresh(item)

    return item


@router.post("/upload-signature")
def get_upload_signature(
    current_user: User = Depends(get_current_user)
):
    return generate_upload_signature(current_user.id)


@router.post(
    "/{item_id}/image",
    response_model=ClothingItemResponse
)
def associate_clothing_image(
    item_id: int,
    image_data: CloudinaryImageAssociation,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    item = db.scalar(
        select(ClothingItem).where(
            ClothingItem.id == item_id,
            ClothingItem.user_id == current_user.id
        )
    )

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found"
        )

    expected_folder = (
        f"enstyra/users/{current_user.id}/wardrobe/"
    )

    public_id = image_data.public_id

    if not public_id.startswith(expected_folder):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This image does not belong to your account"
        )

    try:
        resource = cloudinary.api.resource(
            public_id,
            resource_type="image"
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to verify the uploaded image"
        )

    allowed_formats = {"jpg", "jpeg", "png", "webp"}

    if resource.get("format", "").lower() not in allowed_formats:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format"
        )

    if resource.get("bytes", 0) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image exceeds the 10 MB limit"
        )

    item.image_url = resource["secure_url"]
    item.cloudinary_public_id = resource["public_id"]

    db.commit()
    db.refresh(item)

    return item


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_200_OK
)
def delete_clothing_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    item = db.scalar(
        select(ClothingItem).where(
            ClothingItem.id == item_id,
            ClothingItem.user_id == current_user.id
        )
    )

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found"
        )

    db.delete(item)
    db.commit()

    return {
        "message": "Clothing item deleted successfully"
    }
