import json
import shutil
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile, File, status
from .deps import get_image_service
from ..services.image_service import ImageService
from ..routers.auth import require_admin
from sqlalchemy.orm import Session
from ..database import get_db
from ..models.product import Product
from ..schemas.products import CreateProductRequest, UpdateProductRequest, ProductResponse
from ..models.cart_product import CartProduct
from ..models.order_product import OrderProduct
from typing import List, Optional
from ..extensions import limiter

UPLOADS_DIR = Path(__file__).parent.parent.parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)]
)


async def parse_create_product(
    title: str = Form(...),
    category: str = Form(...),
    price: float = Form(...),
    rating: Optional[float] = Form(None),
) -> CreateProductRequest:
    return CreateProductRequest(title=title, category=category, price=price, rating=rating)

async def parse_update_product(
    title: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    price: Optional[float] = Form(None),
    rating: Optional[float] = Form(None),
) -> UpdateProductRequest:
    return UpdateProductRequest(
        title=title,
        category=category,
        price=price,
        rating=rating,
    )

@router.post("/products", response_model=ProductResponse)
@limiter.limit("30/minute")
async def create_product(request: Request,
                         image: UploadFile, 
                         data: CreateProductRequest = Depends(parse_create_product),
                         db: Session = Depends(get_db), 
                         image_service: ImageService=Depends(get_image_service)):

    
    product = Product(
        title=data.title,
        category=data.category,
        price=data.price,
        rating=data.rating or 0.0,
        img_key="",
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    
    object_key = await image_service.create_image(
        product_id=product.id,
        upload_file=image,
        content_type=image.content_type,
    )
    
    product.img_key = object_key
    db.commit()
    
    return ProductResponse(
        id=product.id,
        title=product.title,
        category=product.category,
        price=product.price,
        rating=product.rating,
        image_url=image_service.get_image_url(product.img_key) if product.img_key else None,
        created_at=product.created_at,
        updated_at=product.updated_at
    )

@router.get("/products", response_model=List[ProductResponse])
@limiter.limit("30/minute")
async def list_products(request: Request, 
                        limit: int = 100, 
                        skip: int = 0,
                        db: Session = Depends(get_db),  
                        image_service: ImageService = Depends(get_image_service)):
    prods = db.query(Product).offset(skip).limit(limit).all()
    return [
        ProductResponse(
            id=str(p.id),
            title=p.title,
            category=p.category,
            price=p.price,
            rating=p.rating,
            image_url=image_service.get_image_url(p.img_key) if p.img_key else None,
            created_at=p.created_at,
            updated_at=p.updated_at
        )
        for p in prods
    ]


@router.put("/products/{product_id}", response_model=ProductResponse)
@limiter.limit("30/minute")
async def update_product(request: Request, 
                         product_id: str, 
                         image: UploadFile | None = File(None), 
                         data: UpdateProductRequest = Depends(parse_update_product), 
                         db: Session = Depends(get_db),
                         image_service: ImageService = Depends(get_image_service)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    
    for field, val in data.model_dump().items():
        if val is not None:
            setattr(product, field, val)
            
    if image is not None:
        if image.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=400, detail="Unsupported image type")

        object_key = await image_service.create_image(
            product_id=product.id,
            upload_file=image,
            content_type=image.content_type,
        )
        product.img_key = object_key
    
    db.commit()
    db.refresh(product)
    return ProductResponse(
        id=product.id,
        title=product.title,
        category=product.category,
        price=product.price,
        rating=product.rating,
        image_url=image_service.get_image_url(product.img_key) if product.img_key else None,
        created_at=product.created_at,
        updated_at=product.updated_at
    )



@router.delete("/products/{product_id}")
@limiter.limit("30/minute")
async def delete_product(request: Request, 
                         product_id: str, 
                         db: Session = Depends(get_db),
                         image_service: ImageService = Depends(get_image_service)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    if getattr(product, "img_key", None):
        await image_service.delete_image(product.img_key)

    # Soft-delete: mark product inactive so order history remains intact
    try:
        # remove any pending cart entries referencing this product
        try:
            db.query(CartProduct).filter(CartProduct.product_id == product.id).delete(synchronize_session=False)
            db.commit()
        except Exception:
            db.rollback()

        product.is_active = False
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to deactivate product")

    return {"msg": "deleted"}

@router.post("/products/{product_id}/image", response_model=ProductResponse)
@limiter.limit("30/minute")
async def upload_product_image(request: Request, product_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported image type")

    contents = await file.read()
    if len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image exceeds 5 MB limit")

    ext = Path(file.filename or "img").suffix or ".jpg"
    filename = f"{uuid4().hex}{ext}"
    dest = UPLOADS_DIR / filename
    dest.write_bytes(contents)

    product.img_key = f"/uploads/{filename}"
    db.commit()
    db.refresh(product)
    return product