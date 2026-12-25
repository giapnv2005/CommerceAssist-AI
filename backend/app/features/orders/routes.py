from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import or_

from ...database import get_db
from ...models import Order
from ...models.order import OrderStatus
from ..accounts.access import require_customer, require_staff
from ..backoffice.service import record_audit
from .service import (
    STAFF_ALLOWED_TRANSITIONS,
    calculate_shipping_fee,
    change_status,
    checkout,
    confirm_sandbox_payment,
    evaluate_voucher,
    order_data,
    sign_sandbox_payment,
)

router = APIRouter(tags=["shop orders"])


class Line(BaseModel):
    id: UUID
    variant_id: UUID | None = None
    expected_price: int | None = Field(default=None, gt=0)
    quantity: int = Field(ge=1, le=20)


class Checkout(BaseModel):
    request_id: UUID
    recipient: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{9,15}$")]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)]
    payment_method: Literal["cod", "vnpay_sandbox"] = "cod"
    voucher_code: str | None = Field(default=None, max_length=40)
    items: list[Line] = Field(min_length=1, max_length=50)


class VoucherPreviewInput(BaseModel):
    code: str | None = Field(default=None, max_length=40)
    subtotal: int = Field(ge=0, le=9_999_999_999)


class Transition(BaseModel):
    status: Literal["confirmed", "shipping", "fulfilled", "cancelled"]
    tracking_code: str | None = Field(default=None, max_length=80)


class SandboxCallback(BaseModel):
    action: Literal["success", "cancel"]
    signature: str = Field(min_length=16, max_length=128)


def shop_orders(db):
    return db.query(Order).filter(Order.currency == "VND", Order.request_id.is_not(None))


def _filter_orders(query, status: str, q: str):
    if status and status in OrderStatus.__members__:
        query = query.filter(Order.status == OrderStatus[status])
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Order.recipient.ilike(term), Order.phone.ilike(term), Order.tracking_code.ilike(term)))
    return query


@router.post("/vouchers/preview")
def preview_voucher(data: VoucherPreviewInput, db=Depends(get_db)):
    subtotal = Decimal(data.subtotal)
    voucher, discount = evaluate_voucher(db, data.code, subtotal, lock=False)
    shipping_fee = calculate_shipping_fee(subtotal)
    return {
        "voucher_code": voucher.code if voucher else None,
        "subtotal": int(subtotal),
        "shipping_fee": int(shipping_fee),
        "discount_amount": int(discount),
        "total": int(max(Decimal("0"), subtotal + shipping_fee - discount)),
    }


@router.post("/orders", status_code=201)
def place_order(data: Checkout, user=Depends(require_customer), db=Depends(get_db)):
    return checkout(db, user, data)


@router.get("/orders")
def customer_orders(
    response: Response,
    status: str = "",
    page: int | None = Query(None, ge=1),
    size: int = Query(20, ge=1, le=100),
    user=Depends(require_customer),
    db=Depends(get_db),
):
    query = _filter_orders(shop_orders(db).filter(Order.user_id == user.id), status, "")
    total = query.count()
    response.headers["X-Total-Count"] = str(total)
    query = query.order_by(Order.created_at.desc())
    if page is not None:
        query = query.offset((page - 1) * size).limit(size)
    return [order_data(o) for o in query.all()]


@router.get("/orders/{order_id}/sandbox-payment")
def sandbox_payment_session(order_id: UUID, user=Depends(require_customer), db=Depends(get_db)):
    order = shop_orders(db).filter(Order.id == order_id, Order.user_id == user.id).first()
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    if order.payment_method != "vnpay_sandbox":
        raise HTTPException(400, "Đơn hàng thanh toán COD không có phiên thanh toán online")
    amount = int(order.total_amount)
    signature = sign_sandbox_payment(order.id, amount)
    return {
        "order_id": order.id,
        "amount": amount,
        "status": order.status.value,
        "payment_status": order.payment_status,
        "signature": signature,
        "qr_payload": f"TECHNOVA-SANDBOX|ORDER:{str(order.id)[:8].upper()}|AMOUNT:{amount}|SIG:{signature[:12]}",
        "recipient": order.recipient,
    }


@router.post("/orders/{order_id}/sandbox-payment/callback")
def sandbox_payment_callback(
    order_id: UUID,
    data: SandboxCallback,
    user=Depends(require_customer),
    db=Depends(get_db),
):
    order = shop_orders(db).filter(Order.id == order_id, Order.user_id == user.id).with_for_update().first()
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    return confirm_sandbox_payment(db, order, data.action, data.signature)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: UUID, user=Depends(require_customer), db=Depends(get_db)):
    order = shop_orders(db).filter(Order.id == order_id, Order.user_id == user.id).with_for_update().first()
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    return change_status(db, order, OrderStatus.cancelled, {OrderStatus.pending, OrderStatus.confirmed})


@router.get("/operations/orders", dependencies=[Depends(require_staff)])
def staff_orders(
    response: Response,
    status: str = "",
    q: str = Query("", max_length=120),
    page: int | None = Query(None, ge=1),
    size: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
):
    query = _filter_orders(shop_orders(db), status, q)
    total = query.count()
    response.headers["X-Total-Count"] = str(total)
    query = query.order_by(Order.created_at.desc())
    if page is not None:
        query = query.offset((page - 1) * size).limit(size)
    return [order_data(o) for o in query.all()]


@router.patch("/operations/orders/{order_id}")
def staff_transition(order_id: UUID, data: Transition, staff=Depends(require_staff), db=Depends(get_db)):
    order = shop_orders(db).filter(Order.id == order_id).with_for_update().first()
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    target = OrderStatus(data.status)
    allowed_from = {src for src, targets in STAFF_ALLOWED_TRANSITIONS.items() if target in targets}
    record_audit(db, staff, "order.status", "order", order.id, {"to": target.value, "tracking_code": data.tracking_code})
    return change_status(db, order, target, allowed_from, tracking_code=data.tracking_code)
