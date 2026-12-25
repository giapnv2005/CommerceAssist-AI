from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...database import get_db
from ...routers.deps import get_image_service
from ..accounts.access import require_customer
from .service import clear_active_cart, merge_guest_items, serialize_cart, set_item_quantity

router = APIRouter(prefix="/cart", tags=["shop cart"])


class QuantityInput(BaseModel):
    variant_id: UUID | None = None
    quantity: int = Field(ge=0, le=20)


class GuestLine(BaseModel):
    id: UUID
    variant_id: UUID | None = None
    quantity: int = Field(ge=1, le=20)


class MergeInput(BaseModel):
    items: list[GuestLine] = Field(default_factory=list, max_length=50)


@router.get("")
def get_cart(user=Depends(require_customer), db: Session = Depends(get_db), images=Depends(get_image_service)):
    return serialize_cart(db, user, images)


@router.put("/items/{product_id}")
def upsert_item(
    product_id: UUID,
    data: QuantityInput,
    user=Depends(require_customer),
    db: Session = Depends(get_db),
    images=Depends(get_image_service),
):
    return set_item_quantity(db, user, product_id, data.quantity, images, data.variant_id)


@router.delete("/items/{product_id}")
def delete_item(
    product_id: UUID,
    variant_id: UUID | None = None,
    user=Depends(require_customer),
    db: Session = Depends(get_db),
    images=Depends(get_image_service),
):
    return set_item_quantity(db, user, product_id, 0, images, variant_id)


@router.post("/merge")
def merge_cart(
    data: MergeInput,
    user=Depends(require_customer),
    db: Session = Depends(get_db),
    images=Depends(get_image_service),
):
    return merge_guest_items(db, user, data.items, images)


@router.delete("")
def clear_cart(user=Depends(require_customer), db: Session = Depends(get_db)):
    clear_active_cart(db, user)
    return {"items": [], "subtotal": 0}
