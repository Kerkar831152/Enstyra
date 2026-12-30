
from io import BytesIO
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen
from urllib.error import URLError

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
from app.schemas.user import FashionContext

from app.ml.outfit_analyzer import analyze_outfit
from app.ml.clothing_analyzer import analyze_clothing
from app.ml.recommendation.outfit_recommender import (
    recommend_personalized_products,
)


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

ALLOWED_IMAGE_FORMATS = {
    "jpg",
    "jpeg",
    "png",
    "webp"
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
# GENERATE WARDROBE RECOMMENDATIONS
# ==========================================

@router.get("/recommendations")
def get_wardrobe_recommendations(
    top_k: int = Query(default=10, ge=1, le=10),
    saved_signatures: str | None = Query(default=None, max_length=10000),
    fashion_context: FashionContext | None = Query(default=None),
    refresh_external_images: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Fetch only the authenticated user's wardrobe.
    wardrobe_items = db.scalars(
        select(ClothingItem)
        .where(ClothingItem.user_id == current_user.id)
        .order_by(ClothingItem.created_at.desc())
    ).all()

    wardrobe_data = [
        {
            "id": item.id,
            "name": item.name,
            "category": item.category,
            "color": item.color,
            "pattern": item.pattern,
            "season": item.season,
            "image_url": item.image_url
        }
        for item in wardrobe_items
    ]

    skipped_items = sum(1 for item in wardrobe_data if not item["image_url"])
    saved = [
        signature
        for signature in (saved_signatures or "").split(",")
        if signature
    ][:100]
    saved_preferences = current_user.style_preferences or {}
    selected_context = (
        fashion_context
        or saved_preferences.get("fashion_context")
        or "streetwear"
    )

    try:
        result = recommend_personalized_products(
            wardrobe_data,
            user_id=current_user.id,
            gender=current_user.gender,
            style_preferences=current_user.style_preferences or {},
            top_k=top_k,
            saved_signatures=saved,
            fashion_context=selected_context,
            force_refresh_external_images=refresh_external_images,
        )

        result["skipped_items"] = skipped_items

        return result

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Recommendation model files are missing."
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The recommendation model could not run."
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc)
        ) from exc

    except (URLError, TimeoutError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Unable to retrieve wardrobe images from Cloudinary. "
                "Check the uploaded images and try again."
            )
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while generating recommendations."
        ) from exc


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

        analysis = analyze_outfit(temp_path)

        analysis["image"] = filename

        saved_analysis = OutfitAnalysis(
            user_id=current_user.id,
            original_filename=filename,
            analysis_data=analysis
        )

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
# AND RUN AUTOMATIC ML ANALYSIS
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
    # 1. Find the user's clothing item.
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

    # 2. Verify Cloudinary folder ownership.
    expected_folder = (
        f"enstyra/users/{current_user.id}/wardrobe/"
    )

    public_id = image_data.public_id

    if not public_id.startswith(expected_folder):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This image does not belong to your account"
        )

    # 3. Verify the Cloudinary resource.
    try:
        resource = cloudinary.api.resource(
            public_id,
            resource_type="image"
        )

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to verify the uploaded image"
        ) from exc

    image_format = resource.get("format", "").lower()

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format"
        )

    if resource.get("bytes", 0) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image exceeds the 10 MB limit"
        )

    # 4. Download the verified Cloudinary image.
    try:
        request = Request(
            resource["secure_url"],
            headers={
                "User-Agent": "ENSTYRA/1.0"
            }
        )

        with urlopen(request, timeout=30) as response:
            image_bytes = response.read(MAX_IMAGE_SIZE + 1)

    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve the uploaded image"
        ) from exc

    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Downloaded image exceeds the 10 MB limit"
        )

    # 5. Validate the downloaded image.
    try:
        with Image.open(BytesIO(image_bytes)) as uploaded_image:
            uploaded_image.verify()

    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file"
        ) from exc

    # 6. Save image temporarily for ML inference.
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=f".{image_format}",
            delete=False
        ) as temp_file:
            temp_file.write(image_bytes)
            temp_path = temp_file.name

        # 7. Run fine-tuned FashionCLIP + U2Net analysis.
        analysis = analyze_clothing(temp_path)

        # 8. Update wardrobe item with analyzed image data.
        dominant_colors = analysis["dominant_colors"]
        predicted_category = analysis["category"]["name"]
        category_score = analysis["category"]["score"]

        category_map = {
            "Tshirts": "Tops",
            "Shirts": "Tops",
            "Kurtas": "Tops",
            "Tops": "Tops",
            "Briefs": "Bottoms",
            "Bra": "Tops",
            "Dresses": "Dresses",
            "Sarees": "Dresses",
            "Sweatshirts": "Tops",
            "Sweaters": "Tops",
            "Jackets": "Outerwear",
            "Innerwear Vests": "Tops",
            "Kurtis": "Tops",
            "Tunics": "Tops",
            "Nightdress": "Dresses",
        }
        mapped_category = category_map.get(predicted_category)

        if mapped_category and category_score >= 0.35:
            item.category = mapped_category

        item.color = (
            dominant_colors[0]["name"]
            if dominant_colors
            else None
        )

        item.image_url = resource["secure_url"]
        item.cloudinary_public_id = resource["public_id"]

        # 9. Save changes in PostgreSQL.
        db.commit()
        db.refresh(item)

        return item

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Clothing analysis failed. Please try again."
        ) from exc

    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)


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
