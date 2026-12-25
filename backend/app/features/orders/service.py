from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import hmac
import os

from fastapi import HTTPException

from ...models import Cart, CartProduct, Order, OrderProduct, User
from ...models.cart import CartStatus
from ...models.order import OrderStatus
from ..catalog.inventory import load_inventory
from .models import Voucher

FREE_SHIPPING_THRESHOLD = Decimal("5000000")
STANDARD_SHIPPING_FEE = Decimal("30000")

STAFF_ALLOWED_TRANSITIONS = {
    OrderStatus.pending: {OrderStatus.confirmed, OrderStatus.shipping, OrderStatus.fulfilled, OrderStatus.cancelled},
    OrderStatus.confirmed: {OrderStatus.shipping, OrderStatus.fulfilled, OrderStatus.cancelled},
    OrderStatus.shipping: {OrderStatus.fulfilled, OrderStatus.cancelled},
}


def calculate_shipping_fee(subtotal: Decimal) -> Decimal:
    if subtotal <= 0 or subtotal >= FREE_SHIPPING_THRESHOLD:
        return Decimal("0")
    return STANDARD_SHIPPING_FEE


def sign_sandbox_payment(order_id, amount: int) -> str:
    secret = os.getenv("SECRET_KEY", "sandbox-secret").encode()
    message = f"{order_id}:{amount}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_sandbox_signature(order_id, amount: int, signature: str) -> bool:
    expected = sign_sandbox_payment(order_id, amount)
    return hmac.compare_digest(expected, signature or "")


def evaluate_voucher(db, raw_code: str | None, subtotal: Decimal, lock: bool = False):
    if not raw_code or not raw_code.strip():
        return None, Decimal("0")
    code = raw_code.strip().upper()
    query = db.query(Voucher).filter(Voucher.code == code)
    voucher = query.with_for_update().first() if lock else query.first()
    if voucher is None or not voucher.is_active:
        raise HTTPException(404, "Mã giảm giá không tồn tại hoặc đã ngừng áp dụng")
    if voucher.expires_at and voucher.expires_at < datetime.now(timezone.utc):
        raise HTTPException(422, "Mã giảm giá đã hết hạn")
    if voucher.usage_limit is not None and voucher.used_count >= voucher.usage_limit:
        raise HTTPException(422, "Mã giảm giá đã hết lượt sử dụng")
    if subtotal < Decimal(voucher.min_order_amount):
        raise HTTPException(422, f"Đơn hàng tối thiểu {int(voucher.min_order_amount):,} ₫ để áp dụng mã {code}")
    if voucher.discount_type == "percent":
        discount = (subtotal * Decimal(voucher.discount_value) / Decimal("100")).quantize(Decimal("1"))
        if voucher.max_discount is not None:
            discount = min(discount, Decimal(voucher.max_discount))
    else:
        discount = Decimal(voucher.discount_value)
    discount = min(discount, subtotal)
    return voucher, discount


def order_data(order):
    subtotal = sum(int(line.subtotal) for line in order.order_products)
    payment_method = getattr(order, "payment_method", "cod") or "cod"
    payment_status = getattr(order, "payment_status", "unpaid") or "unpaid"
    return {
        "id": order.id,
        "status": order.status.value,
        "subtotal": subtotal,
        "shipping_fee": int(getattr(order, "shipping_fee", 0) or 0),
        "discount_amount": int(getattr(order, "discount_amount", 0) or 0),
        "voucher_code": getattr(order, "voucher_code", None),
        "total": int(order.total_amount),
        "payment_method": payment_method,
        "payment_status": payment_status,
        "tracking_code": getattr(order, "tracking_code", None),
        "paid_at": getattr(order, "paid_at", None),
        "created_at": order.created_at,
        "recipient": order.recipient,
        "address": order.address,
        "phone": order.phone,
        "items": [
            {
                "product_id": line.product_id,
                "title": line.product.title,
                "variant_id": line.variant_id,
                "variant_name": line.variant_name,
                "variant_sku": line.variant_sku,
                "quantity": line.quantity,
                "price": int(line.unit_price),
            }
            for line in order.order_products
        ],
    }


def checkout(db, user, data):
    db.query(User).filter(User.id == user.id).with_for_update().one()
    existing = db.query(Order).filter(Order.request_id == data.request_id, Order.user_id == user.id).first()
    if existing:
        return order_data(existing)

    payment_method = getattr(data, "payment_method", "cod") or "cod"
    order = Order(
        user_id=user.id,
        request_id=data.request_id,
        currency="VND",
        recipient=data.recipient,
        phone=data.phone,
        address=data.address,
        payment_method=payment_method,
        payment_status="unpaid",
        total_amount=0,
    )
    quantities = {}
    for item in data.items:
        key = (item.id, item.variant_id)
        quantities[key] = quantities.get(key, 0) + item.quantity
        if quantities[key] > 20:
            raise HTTPException(422, "Tối đa 20 sản phẩm mỗi mã")

    inventory = load_inventory(db, {pid for pid, _ in quantities}, lock=True)
    for requested in data.items:
        item = inventory.get((requested.id, requested.variant_id))
        if item and requested.expected_price is not None and requested.expected_price != item.price:
            raise HTTPException(409, "Giá sản phẩm đã thay đổi. Mở lại giỏ hàng để kiểm tra giá mới.")
    subtotal = Decimal("0")
    for (product_id, variant_id), quantity in quantities.items():
        item = inventory.get((product_id, variant_id))
        if item is None or item.price <= 0 or item.stock < quantity:
            raise HTTPException(409, "Sản phẩm hoặc phiên bản không còn bán hoặc không đủ tồn kho")
        item.stock -= quantity
        line_subtotal = Decimal(item.price) * quantity
        subtotal += line_subtotal
        order.order_products.append(
            OrderProduct(
                product_id=product_id,
                variant_id=variant_id,
                variant_name=item.name if variant_id else None,
                variant_sku=item.sku if variant_id else None,
                quantity=quantity,
                unit_price=item.price,
                subtotal=line_subtotal,
            )
        )

    voucher, discount = evaluate_voucher(db, getattr(data, "voucher_code", None), subtotal, lock=True)
    shipping_fee = calculate_shipping_fee(subtotal)
    final_total = max(Decimal("0"), subtotal + shipping_fee - discount)
    if final_total > Decimal("9999999999"):
        raise HTTPException(422, "Đơn hàng vượt quá 9.999.999.999 ₫")

    order.shipping_fee = shipping_fee
    order.discount_amount = discount
    order.voucher_code = voucher.code if voucher else None
    order.total_amount = final_total
    if voucher:
        voucher.used_count += 1

    db.add(order)
    cart = db.query(Cart).filter(Cart.user_id == user.id, Cart.status == CartStatus.active).first()
    if cart:
        db.query(CartProduct).filter(CartProduct.cart_id == cart.id).delete(synchronize_session=False)
    db.commit()
    db.refresh(order)
    return order_data(order)


def _restore_stock(db, order):
    lines = order.order_products
    inventory = load_inventory(db, {line.product_id for line in lines}, lock=True, restoring=True)
    for line in lines:
        inventory[line.product_id, line.variant_id].stock += line.quantity


def change_status(db, order, target, allowed, tracking_code: str | None = None):
    if order.status == target:
        if tracking_code and not order.tracking_code:
            order.tracking_code = tracking_code.strip()
            db.commit()
        return order_data(order)
    if order.status not in allowed:
        raise HTTPException(409, "Đơn không thể chuyển sang trạng thái này")
    if target == OrderStatus.cancelled:
        _restore_stock(db, order)
        if order.payment_status == "paid":
            order.payment_status = "refunded"
    if target == OrderStatus.fulfilled and order.payment_method == "cod":
        order.payment_status = "paid"
        order.paid_at = order.paid_at or datetime.now(timezone.utc)
    if tracking_code is not None and tracking_code.strip():
        order.tracking_code = tracking_code.strip()
    order.status = target
    db.commit()
    return order_data(order)


def confirm_sandbox_payment(db, order, action: str, signature: str):
    if order.payment_method != "vnpay_sandbox":
        raise HTTPException(400, "Đơn hàng không sử dụng thanh toán Sandbox")
    if not verify_sandbox_signature(order.id, int(order.total_amount), signature):
        raise HTTPException(400, "Chữ ký giao dịch không hợp lệ")
    if action == "success":
        if order.payment_status == "paid":
            return order_data(order)
        if order.status != OrderStatus.pending:
            raise HTTPException(409, "Đơn hàng không còn ở trạng thái chờ thanh toán")
        order.payment_status = "paid"
        order.status = OrderStatus.confirmed
        order.paid_at = datetime.now(timezone.utc)
        db.commit()
        return order_data(order)
    if action == "cancel":
        return change_status(db, order, OrderStatus.cancelled, {OrderStatus.pending})
    raise HTTPException(400, "Hành động thanh toán không hợp lệ")
