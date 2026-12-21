from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import or_

from ...database import get_db
from ...models.product import Product
from ...routers.auth import require_admin
from ...routers.deps import get_image_service
from ...schemas.products import Category
from .repository import catalog, product_data, search_term, vnd_price

router = APIRouter(tags=["shop catalog"])


class ProductInput(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=600)]
    category: Category
    brand: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    description: str = Field(max_length=2000)
    price: int = Field(ge=0, le=99_999_999)
    stock: int = Field(ge=0, le=100_000)
    rating: float = Field(ge=0, le=5, default=0)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_sellable_stock(self):
        if self.price == 0 and self.stock > 0:
            raise ValueError("Cần đặt giá bán VND trước khi nhập tồn kho")
        return self


@router.get("/catalog")
def list_catalog(q: str = Query("", max_length=120), category: str = "", brand: str = "",
                 min_price: int = Query(0, ge=0), max_price: int | None = Query(None, ge=0),
                 sort: Literal["featured", "price_asc", "price_desc", "new"] = "featured",
                 page: int = Query(1, ge=1), size: int = Query(12, ge=1, le=50),
                 db=Depends(get_db), images=Depends(get_image_service)):
    base = catalog(db)
    query = base
    if q.strip():
        for word in q.strip().split():
            query = query.filter(or_(search_term(Product.title, word), search_term(Product.category, word),
                                     search_term(Product.brand, word), search_term(Product.model_code, word)))
    if category:
        query = query.filter(Product.category == category)
    if brand:
        query = query.filter(Product.brand == brand)
    if min_price > 0:
        query = query.filter(vnd_price >= min_price)
    if max_price is not None:
        query = query.filter(vnd_price <= max_price)
    ordering = {
        "featured": (Product.rating.desc(), Product.created_at.desc()),
        "price_asc": (vnd_price.asc().nulls_last(), Product.reference_price.asc()),
        "price_desc": (vnd_price.desc().nulls_last(), Product.reference_price.desc()),
        "new": (Product.created_at.desc(),),
    }
    brand_scope = base.filter(Product.category == category) if category else base
    return {
        "total": query.count(),
        "items": [product_data(p, images) for p in query.order_by(*ordering[sort], Product.id)
                  .offset((page - 1) * size).limit(size)],
        "brands": [name for name, in brand_scope.with_entities(Product.brand).distinct().order_by(Product.brand)],
    }


@router.get("/catalog/{product_id}")
def detail(product_id: UUID, db=Depends(get_db), images=Depends(get_image_service)):
    product = catalog(db).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    return product_data(product, images)


@router.get("/inventory", dependencies=[Depends(require_admin)])
def inventory(db=Depends(get_db), images=Depends(get_image_service)):
    return [product_data(p, images) for p in db.query(Product).filter(Product.brand.is_not(None)).order_by(Product.title)]


@router.post("/inventory", status_code=201, dependencies=[Depends(require_admin)])
def create_product(data: ProductInput, db=Depends(get_db), images=Depends(get_image_service)):
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    return product_data(product, images)


@router.put("/inventory/{product_id}", dependencies=[Depends(require_admin)])
def update_product(product_id: UUID, data: ProductInput, db=Depends(get_db), images=Depends(get_image_service)):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    for key, value in data.model_dump().items():
        setattr(product, key, value)
    db.commit()
    return product_data(product, images)


@router.post("/inventory/{product_id}/image", dependencies=[Depends(require_admin)])
async def upload_image(product_id: UUID, image: UploadFile = File(...), db=Depends(get_db),
                       images=Depends(get_image_service)):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    if image.content_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise HTTPException(422, "Chọn ảnh PNG, JPEG hoặc WebP")
    product.img_key = await images.create_image(product.id, image, image.content_type)
    db.commit()
    return product_data(product, images)
