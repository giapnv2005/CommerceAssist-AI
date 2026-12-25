from fastapi import HTTPException
from sqlalchemy.orm import Session

from ...models import Cart, CartProduct, User
from ...models.cart import CartStatus
from ..catalog.inventory import load_inventory
from ..catalog.repository import product_data

MAX_QTY_PER_ITEM = 20


def get_or_create_active_cart(db: Session, user: User) -> Cart:
    db.query(User).filter(User.id == user.id).with_for_update().one()
    cart = db.query(Cart).filter(Cart.user_id == user.id, Cart.status == CartStatus.active).first()
    if cart is None:
        cart = Cart(user_id=user.id, status=CartStatus.active)
        db.add(cart)
        db.flush()
    return cart


def serialize_cart(db: Session, user: User, image_service):
    cart = db.query(Cart).filter(Cart.user_id == user.id, Cart.status == CartStatus.active).first()
    if cart is None:
        return {"items": [], "subtotal": 0}
    lines = (
        db.query(CartProduct)
        .filter(CartProduct.cart_id == cart.id)
        .order_by(CartProduct.created_at.asc())
        .all()
    )
    inventory = load_inventory(db, {line.product_id for line in lines})
    items = []
    subtotal = 0
    for line in lines:
        item = inventory.get((line.product_id, line.variant_id))
        if not item or item.price <= 0 or item.stock <= 0:
            db.delete(line)
            continue
        line.quantity = min(line.quantity, item.stock, MAX_QTY_PER_ITEM)
        line.unit_price = item.price
        data = product_data(line.product, image_service)
        if line.variant_id:
            data.update(
                variant_id=item.id, variant_name=item.name, variant_sku=item.sku,
                price=int(item.price), sale_price=int(item.price), stock=item.stock,
                currency="VND", can_order=True,
            )
        items.append({"product": data, "quantity": line.quantity})
        subtotal += int(item.price) * line.quantity
    if db.dirty or db.deleted:
        db.commit()
    return {"items": items, "subtotal": subtotal}


def set_item_quantity(db, user, product_id, quantity, image_service, variant_id=None):
    cart = get_or_create_active_cart(db, user)
    line = db.query(CartProduct).filter_by(
        cart_id=cart.id, product_id=product_id, variant_id=variant_id
    ).first()
    if quantity == 0:
        if line:
            db.delete(line)
    else:
        item = load_inventory(db, {product_id}).get((product_id, variant_id))
        if not item or item.price <= 0 or item.stock <= 0:
            raise HTTPException(409, "Sản phẩm hoặc phiên bản đã hết hàng hoặc ngừng bán")
        if not line:
            line = CartProduct(cart_id=cart.id, product_id=product_id, variant_id=variant_id)
            db.add(line)
        line.quantity = min(quantity, item.stock, MAX_QTY_PER_ITEM)
        line.unit_price = item.price
    db.commit()
    return serialize_cart(db, user, image_service)


def merge_guest_items(db, user, incoming, image_service):
    cart = get_or_create_active_cart(db, user)
    existing = {
        (line.product_id, line.variant_id): line
        for line in db.query(CartProduct).filter_by(cart_id=cart.id).all()
    }
    inventory = load_inventory(db, {row.id for row in incoming})
    for row in incoming:
        key = (row.id, row.variant_id)
        item = inventory.get(key)
        if not item or item.price <= 0 or item.stock <= 0:
            continue
        if key not in existing:
            existing[key] = CartProduct(
                cart_id=cart.id, product_id=row.id, variant_id=row.variant_id, quantity=0
            )
            db.add(existing[key])
        line = existing[key]
        line.quantity = min(line.quantity + row.quantity, item.stock, MAX_QTY_PER_ITEM)
        line.unit_price = item.price
    db.commit()
    return serialize_cart(db, user, image_service)


def clear_active_cart(db: Session, user: User):
    cart = db.query(Cart).filter(Cart.user_id == user.id, Cart.status == CartStatus.active).first()
    if cart:
        db.query(CartProduct).filter(CartProduct.cart_id == cart.id).delete(synchronize_session=False)
        db.commit()
