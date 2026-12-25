from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...database import get_db
from ...models import Product, User
from ...routers.auth import require_admin
from ..accounts.access import require_staff
from ..catalog.models import Category, ProductReview, ProductVariant
from ..orders.models import Voucher
from .models import AuditLog
from .service import build_dashboard_metrics, build_revenue_report, record_audit

router = APIRouter(tags=["shop operations"])


class StockUpdate(BaseModel):
    variant_id: UUID | None = None
    expected_stock: int | None = Field(default=None, ge=0)
    stock: int = Field(ge=0, le=100_000)


class ReviewReplyInput(BaseModel):
    reply_content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=1500)]


class CategoryInput(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    slug: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=140)]
    description: str | None = Field(default=None, max_length=500)
    sort_order: int = Field(default=0, ge=0, le=999)
    is_active: bool = True


class VoucherInput(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]
    discount_type: Literal["percent", "fixed"]
    discount_value: Decimal = Field(gt=0)
    min_order_amount: Decimal = Field(default=Decimal("0"), ge=0)
    max_discount: Decimal | None = Field(default=None, ge=0)
    usage_limit: int | None = Field(default=None, ge=1)
    is_active: bool = True
    expires_at: datetime | None = None


class VoucherPatch(BaseModel):
    discount_type: Literal["percent", "fixed"] | None = None
    discount_value: Decimal | None = Field(default=None, gt=0)
    min_order_amount: Decimal | None = Field(default=None, ge=0)
    max_discount: Decimal | None = Field(default=None, ge=0)
    usage_limit: int | None = Field(default=None, ge=1)
    is_active: bool | None = None
    expires_at: datetime | None = None


@router.get("/operations/dashboard")
def dashboard(user=Depends(require_staff), db: Session = Depends(get_db)):
    return build_dashboard_metrics(db, include_revenue=user.role == "admin")


@router.get("/operations/audit-logs", dependencies=[Depends(require_admin)])
def audit_logs(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": str(row.id),
            "actor_username": row.actor_username,
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "detail": row.detail,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/manage/revenue-report", dependencies=[Depends(require_admin)])
def revenue_report(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    return build_revenue_report(db, days=days)


@router.get("/operations/inventory", dependencies=[Depends(require_staff)])
def list_staff_inventory(
    response: Response,
    q: str = Query("", max_length=120),
    low_stock: bool = False,
    limit: int = Query(50, ge=1, le=200),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
):
    stock = func.coalesce(ProductVariant.stock, Product.stock)
    query = db.query(Product, ProductVariant).outerjoin(
        ProductVariant, (ProductVariant.product_id == Product.id) & ProductVariant.is_active.is_(True)
    ).filter(Product.brand.is_not(None))
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(
            Product.title.ilike(like), Product.brand.ilike(like),
            ProductVariant.sku.ilike(like), ProductVariant.name.ilike(like),
        ))
    if low_stock:
        query = query.filter(stock <= 5)
    response.headers["X-Total-Count"] = str(query.count())
    rows = (
        query.order_by(stock.asc(), Product.title.asc(), Product.id, ProductVariant.id)
        .offset((page - 1) * limit).limit(limit).all()
    )
    return [
        {
            "id": str(p.id),
            "title": p.title,
            "brand": p.brand,
            "category": p.category,
            "variant_id": v.id if v else None,
            "sku": v.sku if v else None,
            "variant_name": v.name if v else None,
            "stock": v.stock if v else p.stock,
            "is_active": p.is_active,
        }
        for p, v in rows
    ]


@router.patch("/operations/inventory/{product_id}/stock")
def update_stock(
    product_id: UUID,
    data: StockUpdate,
    user=Depends(require_staff),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id, with_for_update=True)
    if product is None or not product.brand:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    variants = db.query(ProductVariant).filter_by(product_id=product.id, is_active=True)
    item = product
    if data.variant_id:
        item = variants.filter_by(id=data.variant_id).with_for_update().first()
        if item is None:
            raise HTTPException(404, "Không tìm thấy phiên bản đang bán")
    elif variants.first():
        raise HTTPException(409, "Hãy chọn phiên bản để cập nhật tồn kho")
    old_stock = item.stock
    if data.expected_stock is not None and data.expected_stock != old_stock:
        raise HTTPException(409, "Tồn kho đã thay đổi. Tải lại danh sách trước khi cập nhật.")
    item.stock = data.stock
    record_audit(
        db,
        user,
        "inventory.stock.update",
        "product",
        product.id,
        {"old_stock": old_stock, "new_stock": data.stock, "sku": item.sku if data.variant_id else None},
    )
    db.commit()
    return {"id": product.id, "variant_id": data.variant_id, "title": product.title, "stock": item.stock}


@router.get("/operations/reviews", dependencies=[Depends(require_staff)])
def list_operations_reviews(
    status: Literal["all", "unreplied", "replied"] = "all",
    rating: int | None = Query(default=None, ge=1, le=5),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = (
        db.query(ProductReview, User.username, Product.title, Product.brand)
        .join(User, User.id == ProductReview.user_id)
        .join(Product, Product.id == ProductReview.product_id)
    )
    if status == "unreplied":
        query = query.filter(ProductReview.reply_content.is_(None))
    elif status == "replied":
        query = query.filter(ProductReview.reply_content.is_not(None))
    if rating is not None:
        query = query.filter(ProductReview.rating == rating)
    rows = query.order_by(ProductReview.created_at.desc()).limit(limit).all()
    return [
        {
            "id": str(review.id),
            "product_id": str(review.product_id),
            "product_title": title,
            "product_brand": brand,
            "username": username,
            "rating": review.rating,
            "comment": review.comment,
            "reply_content": review.reply_content,
            "replied_by": review.replied_by,
            "replied_at": review.replied_at,
            "created_at": review.created_at,
        }
        for review, username, title, brand in rows
    ]


@router.post("/operations/reviews/{review_id}/reply")
def reply_review(
    review_id: UUID,
    data: ReviewReplyInput,
    user=Depends(require_staff),
    db: Session = Depends(get_db),
):
    review = db.get(ProductReview, review_id)
    if review is None:
        raise HTTPException(404, "Không tìm thấy đánh giá")
    review.reply_content = data.reply_content
    review.replied_by = user.username
    review.replied_at = datetime.now(timezone.utc)
    record_audit(db, user, "review.reply", "product_review", review.id, {"product_id": str(review.product_id)})
    db.commit()
    db.refresh(review)
    return {
        "id": str(review.id),
        "reply_content": review.reply_content,
        "replied_by": review.replied_by,
        "replied_at": review.replied_at,
    }


@router.get("/categories")
def public_categories(db: Session = Depends(get_db)):
    rows = db.query(Category).filter(Category.is_active.is_(True)).order_by(Category.sort_order.asc(), Category.name.asc()).all()
    return [{"id": str(c.id), "name": c.name, "slug": c.slug, "description": c.description, "sort_order": c.sort_order} for c in rows]


@router.get("/manage/categories", dependencies=[Depends(require_admin)])
def list_categories(db: Session = Depends(get_db)):
    rows = db.query(Category).order_by(Category.sort_order.asc(), Category.name.asc()).all()
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "slug": c.slug,
            "description": c.description,
            "sort_order": c.sort_order,
            "is_active": c.is_active,
        }
        for c in rows
    ]


@router.post("/manage/categories", status_code=201)
def create_category(data: CategoryInput, user=Depends(require_admin), db: Session = Depends(get_db)):
    cat = Category(**data.model_dump())
    db.add(cat)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Tên hoặc slug danh mục đã tồn tại")
    record_audit(db, user, "category.create", "category", cat.id, {"name": cat.name})
    db.commit()
    db.refresh(cat)
    return {"id": str(cat.id), "name": cat.name, "slug": cat.slug, "description": cat.description, "sort_order": cat.sort_order, "is_active": cat.is_active}


@router.patch("/manage/categories/{category_id}")
def update_category(category_id: UUID, data: CategoryInput, user=Depends(require_admin), db: Session = Depends(get_db)):
    cat = db.get(Category, category_id)
    if cat is None:
        raise HTTPException(404, "Không tìm thấy danh mục")
    for field, value in data.model_dump().items():
        setattr(cat, field, value)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Tên hoặc slug danh mục đã tồn tại")
    record_audit(db, user, "category.update", "category", cat.id, {"name": cat.name})
    db.commit()
    return {"id": str(cat.id), "name": cat.name, "slug": cat.slug, "description": cat.description, "sort_order": cat.sort_order, "is_active": cat.is_active}


@router.delete("/manage/categories/{category_id}", status_code=204)
def delete_category(category_id: UUID, user=Depends(require_admin), db: Session = Depends(get_db)):
    cat = db.get(Category, category_id)
    if cat is None:
        raise HTTPException(404, "Không tìm thấy danh mục")
    record_audit(db, user, "category.delete", "category", cat.id, {"name": cat.name})
    db.delete(cat)
    db.commit()


def _voucher_data(v: Voucher):
    return {
        "code": v.code,
        "discount_type": v.discount_type,
        "discount_value": float(v.discount_value),
        "min_order_amount": float(v.min_order_amount),
        "max_discount": float(v.max_discount) if v.max_discount is not None else None,
        "usage_limit": v.usage_limit,
        "used_count": v.used_count,
        "is_active": v.is_active,
        "expires_at": v.expires_at,
    }


@router.get("/manage/vouchers", dependencies=[Depends(require_admin)])
def list_vouchers(db: Session = Depends(get_db)):
    rows = db.query(Voucher).order_by(Voucher.code.asc()).all()
    return [_voucher_data(v) for v in rows]


@router.post("/manage/vouchers", status_code=201)
def create_voucher(data: VoucherInput, user=Depends(require_admin), db: Session = Depends(get_db)):
    code = data.code.upper()
    if db.get(Voucher, code) is not None:
        raise HTTPException(409, "Mã giảm giá đã tồn tại")
    voucher = Voucher(
        code=code,
        discount_type=data.discount_type,
        discount_value=data.discount_value,
        min_order_amount=data.min_order_amount,
        max_discount=data.max_discount,
        usage_limit=data.usage_limit,
        is_active=data.is_active,
        expires_at=data.expires_at,
    )
    db.add(voucher)
    record_audit(db, user, "voucher.create", "voucher", code, {"discount_type": data.discount_type})
    db.commit()
    db.refresh(voucher)
    return _voucher_data(voucher)


@router.patch("/manage/vouchers/{code}")
def update_voucher(code: str, data: VoucherPatch, user=Depends(require_admin), db: Session = Depends(get_db)):
    voucher = db.get(Voucher, code.upper())
    if voucher is None:
        raise HTTPException(404, "Không tìm thấy mã giảm giá")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(voucher, field, value)
    record_audit(db, user, "voucher.update", "voucher", voucher.code)
    db.commit()
    db.refresh(voucher)
    return _voucher_data(voucher)


@router.delete("/manage/vouchers/{code}", status_code=204)
def delete_voucher(code: str, user=Depends(require_admin), db: Session = Depends(get_db)):
    voucher = db.get(Voucher, code.upper())
    if voucher is None:
        raise HTTPException(404, "Không tìm thấy mã giảm giá")
    record_audit(db, user, "voucher.delete", "voucher", voucher.code)
    db.delete(voucher)
    db.commit()
