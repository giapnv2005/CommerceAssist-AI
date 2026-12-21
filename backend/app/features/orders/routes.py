from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from ...database import get_db
from ...models import Order
from ...models.order import OrderStatus
from ..accounts.access import require_customer, require_staff
from .service import change_status, checkout, order_data

router = APIRouter(tags=["shop orders"])


class Line(BaseModel):
    id: UUID
    quantity: int = Field(ge=1, le=20)


class Checkout(BaseModel):
    request_id: UUID
    recipient: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{9,15}$")]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)]
    items: list[Line] = Field(min_length=1, max_length=50)


class Transition(BaseModel):
    status: Literal["fulfilled", "cancelled"]


def shop_orders(db):
    return db.query(Order).filter(Order.currency == "VND", Order.request_id.is_not(None))


@router.post("/orders", status_code=201)
def place_order(data: Checkout, user=Depends(require_customer), db=Depends(get_db)):
    return checkout(db, user, data)


@router.get("/orders")
def customer_orders(user=Depends(require_customer), db=Depends(get_db)):
    return [order_data(o) for o in shop_orders(db).filter(Order.user_id == user.id).order_by(Order.created_at.desc())]


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: UUID, user=Depends(require_customer), db=Depends(get_db)):
    order = shop_orders(db).filter(Order.id == order_id, Order.user_id == user.id).with_for_update().first()
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    return change_status(db, order, OrderStatus.cancelled, {OrderStatus.pending})


@router.get("/operations/orders", dependencies=[Depends(require_staff)])
def staff_orders(db=Depends(get_db)):
    return [order_data(o) for o in shop_orders(db).order_by(Order.created_at.desc())]


@router.patch("/operations/orders/{order_id}", dependencies=[Depends(require_staff)])
def staff_transition(order_id: UUID, data: Transition, db=Depends(get_db)):
    order = shop_orders(db).filter(Order.id == order_id).with_for_update().first()
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    return change_status(db, order, OrderStatus(data.status), {OrderStatus.pending})
