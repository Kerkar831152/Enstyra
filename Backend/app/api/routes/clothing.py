
from io import BytesIO
from pathlib import Path
import tempfile

import cloudinary.api

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    status,
    UploadFile
)

from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.deps import get_current_user
from app.core.database import get_db
from app.core.cloudinary import generate_upload_signature

from app.models.user import User
from app.models.clothing_item import ClothingItem
from app.models.outfit_analysis import OutfitAnalysis

from app.schemas.clothing_item import (
    ClothingItemCreate,
    ClothingItemUpdate,
    ClothingItemResponse
)

from app.ml.outfit_analyzer import analyze_outfit


router = APIRouter(
    prefix="/clothing",
    tags=["Clothing"]
)


MAX_IMAGE_SIZE = 10 * 1024 * 1024

ALLOWED_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp"
}


class CloudinaryImageAssociation(BaseModel):
    public_id: str


# ==========================================
# CREATE CLOTHING ITEM
# ==========================================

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


# ==========================================
# GET ALL USER CLOTHING ITEMS
# ==========================================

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


# ==========================================
# GET USER OUTFIT ANALYSIS HISTORY
# ==========================================

@router.get("/analyses")
def get_my_outfit_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    analyses = db.scalars(
        select(OutfitAnalysis)
        .where(OutfitAnalysis.user_id == current_user.id)
        .order_by(OutfitAnalysis.created_at.desc())
        .limit(limit)
    ).all()

    return [
        {
            "analysis_id": analysis.id,
            "user_id": analysis.user_id,
            "original_filename": analysis.original_filename,
            "created_at": analysis.created_at,
            "analysis": analysis.analysis_data
        }
        for analysis in analyses
    ]


# ==========================================
# GET SINGLE CLOTHING ITEM
# ==========================================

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


# ==========================================
# UPDATE CLOTHING ITEM
# ==========================================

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


# ==========================================
# GENERATE CLOUDINARY UPLOAD SIGNATURE
# ==========================================

@router.post("/upload-signature")
def get_upload_signature(
    current_user: User = Depends(get_current_user)
):
    return generate_upload_signature(current_user.id)


# ==========================================
# ANALYZE OUTFIT USING ML
# AND SAVE RESULTS IN POSTGRESQL
# ==========================================

@router.post("/analyze-outfit")
def analyze_uploaded_outfit(
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    filename = image.filename or "upload.jpg"
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format"
        )

    image_data = image.file.read(MAX_IMAGE_SIZE + 1)

    if len(image_data) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image exceeds the 10 MB limit"
        )

    try:
        with Image.open(BytesIO(image_data)) as uploaded_image:
            uploaded_image.verify()

    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file"
        )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=extension,
            delete=False
        ) as temp_file:
            temp_file.write(image_data)
            temp_path = temp_file.name

        # Run ML analysis
        analysis = analyze_outfit(temp_path)

        # Preserve original filename
        analysis["image"] = filename

        # Create database record
        saved_analysis = OutfitAnalysis(
            user_id=current_user.id,
            original_filename=filename,
            analysis_data=analysis
        )

        # Save in PostgreSQL
        db.add(saved_analysis)
        db.commit()
        db.refresh(saved_analysis)

        return {
            "message": "Outfit analysis completed and saved successfully",
            "analysis_id": saved_analysis.id,
            "user_id": current_user.id,
            "analysis": analysis
        }

    except Exception:
        db.rollback()
        raise

    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)

        image.file.close()


# ==========================================
# ASSOCIATE CLOUDINARY IMAGE WITH CLOTHING ITEM
# ==========================================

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

    if resource.get("bytes", 0) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image exceeds the 10 MB limit"
        )

    item.image_url = resource["secure_url"]
    item.cloudinary_public_id = resource["public_id"]

    db.commit()
    db.refresh(item)

    return item


# ==========================================
# DELETE CLOTHING ITEM
# ==========================================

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
