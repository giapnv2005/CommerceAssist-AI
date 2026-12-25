from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from ...database import get_db
from ...models import Order, OrderProduct, User
from ...models.order import OrderStatus
from ...models.product import Product
from ...routers.auth import require_admin
from ...routers.deps import get_image_service
from ...schemas.products import Category
from ..accounts.access import require_customer
from ..backoffice.service import record_audit
from .models import ProductImage, ProductReview, ProductVariant, Wishlist
from .repository import catalog, product_cards, product_data, search_term, sku_totals, vnd_price

router = APIRouter(tags=["shop catalog"])


class ProductInput(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=600)]
    category: Category
    brand: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    description: str = Field(max_length=2000)
    price: int = Field(ge=0, le=999_999_999)
    stock: int = Field(ge=0, le=100_000)
    rating: float = Field(ge=0, le=5, default=0)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_sellable_stock(self):
        if self.price == 0 and self.stock > 0:
            raise ValueError("Cần đặt giá bán VND trước khi nhập tồn kho")
        return self


class VariantEdit(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    price: int = Field(ge=1, le=999_999_999)


class VariantInput(VariantEdit):
    sku: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    attributes: dict[str, str] = Field(default_factory=dict)
    stock: int = Field(ge=0, le=100_000)


class ReviewInput(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1500)]


def _variant_data(v: ProductVariant):
    return {
        "id": v.id,
        "sku": v.sku,
        "name": v.name,
        "attributes": v.attributes or {},
        "price": int(v.price),
        "stock": v.stock,
        "active": v.is_active,
    }


def _detail_payload(db, product: Product, images):
    variants = (
        db.query(ProductVariant)
        .filter(ProductVariant.product_id == product.id, ProductVariant.is_active.is_(True))
        .order_by(ProductVariant.price.asc())
        .all()
    )
    selected = next((v for v in variants if v.stock > 0), variants[0] if variants else None)
    payload = product_data(
        product, images, selected.price if selected else None, sum(v.stock for v in variants)
    )
    extra_images = (
        db.query(ProductImage)
        .filter(ProductImage.product_id == product.id)
        .order_by(ProductImage.position.asc(), ProductImage.created_at.asc())
        .all()
    )
    gallery = []
    if payload["image"]:
        gallery.append({"id": None, "url": payload["image"], "alt_text": product.title})
    for img in extra_images:
        gallery.append({"id": str(img.id), "url": images.get_image_url(img.img_key), "alt_text": img.alt_text or product.title})
    payload["variants"] = [_variant_data(v) for v in variants]
    payload["gallery"] = gallery
    return payload


@router.get("/catalog")
def list_catalog(
    q: str = Query("", max_length=120),
    category: str = "",
    brand: str = "",
    min_price: int = Query(0, ge=0),
    max_price: int | None = Query(None, ge=0),
    sort: Literal["featured", "price_asc", "price_desc", "new"] = "featured",
    page: int = Query(1, ge=1),
    size: int = Query(12, ge=1, le=50),
    db=Depends(get_db),
    images=Depends(get_image_service),
):
    base = catalog(db)
    query = base
    if q.strip():
        for word in q.strip().split():
            query = query.filter(
                or_(
                    search_term(Product.title, word),
                    search_term(Product.category, word),
                    search_term(Product.brand, word),
                    search_term(Product.model_code, word),
                )
            )
    if category:
        query = query.filter(Product.category == category)
    if brand:
        query = query.filter(Product.brand == brand)
    query = query.outerjoin(sku_totals, sku_totals.c.product_id == Product.id)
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
        "items": [
            product_data(p, images, price, stock)
            for p, price, stock in query.add_columns(sku_totals.c.price, sku_totals.c.stock)
            .order_by(*ordering[sort], Product.id).offset((page - 1) * size).limit(size)
        ],
        "brands": [name for name, in brand_scope.with_entities(Product.brand).distinct().order_by(Product.brand)],
    }


@router.get("/catalog/compare")
def compare_products(ids: str = Query(..., min_length=1), db=Depends(get_db), images=Depends(get_image_service)):
    raw_ids = [item.strip() for item in ids.split(",") if item.strip()][:3]
    parsed = []
    for raw in raw_ids:
        try:
            parsed.append(UUID(raw))
        except ValueError:
            raise HTTPException(422, "Danh sách mã sản phẩm so sánh không hợp lệ")
    if not parsed:
        return []
    found = {p.id: p for p in catalog(db).filter(Product.id.in_(parsed)).all()}
    return [_detail_payload(db, found[pid], images) for pid in parsed if pid in found]


@router.get("/catalog/{product_id}")
def detail(product_id: UUID, db=Depends(get_db), images=Depends(get_image_service)):
    product = catalog(db).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    return _detail_payload(db, product, images)


@router.get("/catalog/{product_id}/reviews")
def list_reviews(product_id: UUID, db=Depends(get_db)):
    rows = (
        db.query(ProductReview, User.username)
        .join(User, User.id == ProductReview.user_id)
        .filter(ProductReview.product_id == product_id)
        .order_by(ProductReview.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(review.id),
            "username": username,
            "rating": review.rating,
            "comment": review.comment,
            "reply_content": review.reply_content,
            "replied_by": review.replied_by,
            "replied_at": review.replied_at,
            "verified_purchase": True,
            "created_at": review.created_at,
        }
        for review, username in rows
    ]


@router.post("/catalog/{product_id}/reviews", status_code=201)
def create_review(product_id: UUID, data: ReviewInput, user=Depends(require_customer), db=Depends(get_db)):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    purchased = (
        db.query(OrderProduct)
        .join(Order, Order.id == OrderProduct.order_id)
        .filter(
            Order.user_id == user.id,
            Order.status == OrderStatus.fulfilled,
            OrderProduct.product_id == product_id,
        )
        .first()
    )
    if purchased is None:
        raise HTTPException(403, "Chỉ khách hàng đã mua và hoàn tất đơn hàng mới có thể đánh giá sản phẩm này")
    review = ProductReview(product_id=product_id, user_id=user.id, rating=data.rating, comment=data.comment)
    db.add(review)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Bạn đã đánh giá sản phẩm này rồi")
    avg_rating = db.query(func.avg(ProductReview.rating)).filter(ProductReview.product_id == product_id).scalar()
    product.rating = Decimal(str(round(float(avg_rating or data.rating), 2)))
    db.commit()
    db.refresh(review)
    return {
        "id": str(review.id),
        "username": user.username,
        "rating": review.rating,
        "comment": review.comment,
        "verified_purchase": True,
        "created_at": review.created_at,
    }


@router.get("/reviews/me")
def get_my_reviews(user=Depends(require_customer), db=Depends(get_db), images=Depends(get_image_service)):
    submitted_rows = (
        db.query(ProductReview, Product)
        .join(Product, Product.id == ProductReview.product_id)
        .filter(ProductReview.user_id == user.id)
        .order_by(ProductReview.created_at.desc())
        .all()
    )
    reviewed_ids = {review.product_id for review, _ in submitted_rows}
    purchased_products = (
        db.query(Product)
        .join(OrderProduct, OrderProduct.product_id == Product.id)
        .join(Order, Order.id == OrderProduct.order_id)
        .filter(Order.user_id == user.id, Order.status == OrderStatus.fulfilled)
        .distinct()
        .all()
    )
    pending = [product_data(p, images) for p in purchased_products if p.id not in reviewed_ids]
    submitted = [
        {
            "id": str(review.id),
            "product_id": str(product.id),
            "product_title": product.title,
            "product_brand": product.brand,
            "product_image": product_data(product, images)["image"],
            "rating": review.rating,
            "comment": review.comment,
            "created_at": review.created_at,
        }
        for review, product in submitted_rows
    ]
    return {"pending": pending, "submitted": submitted}


@router.get("/wishlist")
def get_wishlist(user=Depends(require_customer), db=Depends(get_db), images=Depends(get_image_service)):
    products = (
        catalog(db)
        .join(Wishlist, Wishlist.product_id == Product.id)
        .filter(Wishlist.user_id == user.id)
        .order_by(Wishlist.created_at.desc())
        .all()
    )
    return product_cards(db, products, images)


@router.post("/wishlist/{product_id}", status_code=201)
def add_wishlist(product_id: UUID, user=Depends(require_customer), db=Depends(get_db)):
    if catalog(db).filter(Product.id == product_id).first() is None:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    exists = db.query(Wishlist).filter(Wishlist.user_id == user.id, Wishlist.product_id == product_id).first()
    if exists is None:
        db.add(Wishlist(user_id=user.id, product_id=product_id))
        db.commit()
    return {"product_id": str(product_id), "saved": True}


@router.delete("/wishlist/{product_id}", status_code=204)
def remove_wishlist(product_id: UUID, user=Depends(require_customer), db=Depends(get_db)):
    db.query(Wishlist).filter(Wishlist.user_id == user.id, Wishlist.product_id == product_id).delete(synchronize_session=False)
    db.commit()


@router.get("/inventory", dependencies=[Depends(require_admin)])
def inventory(
    response: Response,
    q: str = Query("", max_length=120),
    page: int | None = Query(None, ge=1),
    size: int = Query(30, ge=1, le=100),
    db=Depends(get_db),
    images=Depends(get_image_service),
):
    query = db.query(Product).filter(Product.brand.is_not(None))
    if q.strip():
        for word in q.strip().split():
            query = query.filter(
                or_(
                    search_term(Product.title, word),
                    search_term(Product.brand, word),
                    search_term(Product.category, word),
                )
            )
    response.headers["X-Total-Count"] = str(query.count())
    query = query.order_by(Product.title)
    if page is not None:
        query = query.offset((page - 1) * size).limit(size)
    products = query.all()
    totals = db.query(sku_totals).filter(sku_totals.c.product_id.in_([p.id for p in products]))
    summaries = {row.product_id: row for row in totals} if products else {}
    result = []
    for product in products:
        data = product_data(product, images)
        sku = summaries.get(product.id)
        if sku:
            data.update(has_variants=True, variant_price=int(sku.price), variant_stock=sku.stock)
        result.append(data)
    return result


@router.post("/inventory", status_code=201)
def create_product(data: ProductInput, admin=Depends(require_admin), db=Depends(get_db), images=Depends(get_image_service)):
    product = Product(**data.model_dump())
    db.add(product)
    db.flush()
    record_audit(db, admin, "product.create", "product", product.id, {"title": product.title, "price": int(product.price)})
    db.commit()
    return product_data(product, images)


@router.put("/inventory/{product_id}")
def update_product(
    product_id: UUID,
    data: ProductInput,
    admin=Depends(require_admin),
    db=Depends(get_db),
    images=Depends(get_image_service),
):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    for key, value in data.model_dump().items():
        setattr(product, key, value)
    record_audit(db, admin, "product.update", "product", product.id, {"price": data.price, "stock": data.stock, "active": data.is_active})
    db.commit()
    return product_data(product, images)


@router.post("/inventory/{product_id}/image", dependencies=[Depends(require_admin)])
async def upload_image(
    product_id: UUID,
    image: UploadFile = File(...),
    db=Depends(get_db),
    images=Depends(get_image_service),
):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    product.img_key = await images.create_image(product.id, image, image.content_type)
    db.commit()
    return product_data(product, images)


@router.post("/inventory/{product_id}/images", status_code=201, dependencies=[Depends(require_admin)])
async def add_gallery_image(
    product_id: UUID,
    image: UploadFile = File(...),
    db=Depends(get_db),
    images=Depends(get_image_service),
):
    product = db.get(Product, product_id)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    key = await images.create_image(product.id, image, image.content_type)
    pos = db.query(ProductImage).filter(ProductImage.product_id == product.id).count()
    entry = ProductImage(product_id=product.id, img_key=key, alt_text=product.title, position=pos)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"id": str(entry.id), "url": images.get_image_url(entry.img_key), "alt_text": entry.alt_text}


@router.get("/inventory/{product_id}/variants", dependencies=[Depends(require_admin)])
def inventory_variants(product_id: UUID, db=Depends(get_db)):
    rows = db.query(ProductVariant).filter_by(product_id=product_id, is_active=True).order_by(
        ProductVariant.price, ProductVariant.sku
    )
    return [_variant_data(row) for row in rows]


@router.patch("/inventory/{product_id}/variants/{variant_id}")
def update_variant(product_id: UUID, variant_id: UUID, data: VariantEdit, admin=Depends(require_admin), db=Depends(get_db)):
    variant = db.query(ProductVariant).filter_by(
        product_id=product_id, id=variant_id, is_active=True
    ).with_for_update().first()
    if variant is None:
        raise HTTPException(404, "Không tìm thấy phiên bản")
    previous = {"name": variant.name, "price": int(variant.price)}
    variant.name = data.name
    variant.price = data.price
    record_audit(db, admin, "variant.update", "product", product_id, {
        "sku": variant.sku, "previous": previous, "name": data.name, "price": data.price,
    })
    db.commit()
    return _variant_data(variant)


@router.post("/inventory/{product_id}/variants", status_code=201)
def create_variant(product_id: UUID, data: VariantInput, admin=Depends(require_admin), db=Depends(get_db)):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    variant = ProductVariant(product_id=product_id, **data.model_dump())
    db.add(variant)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Mã SKU đã tồn tại")
    record_audit(db, admin, "variant.create", "product", product_id, {"sku": variant.sku, "name": variant.name})
    db.commit()
    return _variant_data(variant)


@router.delete("/inventory/{product_id}/variants/{variant_id}", status_code=204)
def delete_variant(product_id: UUID, variant_id: UUID, admin=Depends(require_admin), db=Depends(get_db)):
    db.get(Product, product_id, with_for_update=True)
    variant = db.query(ProductVariant).filter_by(
        id=variant_id, product_id=product_id, is_active=True
    ).with_for_update().first()
    if variant is None:
        raise HTTPException(404, "Không tìm thấy biến thể")
    record_audit(db, admin, "variant.delete", "product", product_id, {"sku": variant.sku})
    variant.is_active = False
    db.commit()
