from fastapi import HTTPException
from sqlalchemy.orm import Session

from ...models import Cart, CartProduct, Product, User
from ...models.cart import CartStatus
from ..catalog.repository import product_data

MAX_QTY_PER_ITEM = 20


def get_or_create_active_cart(db: Session, user: User) -> Cart:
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
        .join(Product, CartProduct.product_id == Product.id)
        .filter(CartProduct.cart_id == cart.id)
        .order_by(CartProduct.created_at.asc())
        .all()
    )
    items = []
    subtotal = 0
    changed = False
    for line in lines:
        product = line.product
        if not product or not product.brand or not product.is_active or product.price <= 0 or product.stock <= 0:
            db.delete(line)
            changed = True
            continue
        capped = min(line.quantity, product.stock, MAX_QTY_PER_ITEM)
        if capped != line.quantity:
            line.quantity = capped
            changed = True
        if line.unit_price != product.price:
            line.unit_price = product.price
            changed = True
        data = product_data(product, image_service)
        items.append({"product": data, "quantity": line.quantity})
        subtotal += int(product.price) * line.quantity
    if changed:
        db.commit()
    return {"items": items, "subtotal": subtotal}


def set_item_quantity(db: Session, user: User, product_id, quantity: int, image_service):
    cart = get_or_create_active_cart(db, user)
    existing = (
        db.query(CartProduct)
        .filter(CartProduct.cart_id == cart.id, CartProduct.product_id == product_id)
        .first()
    )
    if quantity <= 0:
        if existing:
            db.delete(existing)
            db.commit()
        return serialize_cart(db, user, image_service)
    product = db.get(Product, product_id)
    if product is None or not product.brand or not product.is_active or product.price <= 0:
        raise HTTPException(404, "Sản phẩm không còn mở bán")
    if product.stock <= 0:
        raise HTTPException(409, "Sản phẩm đã hết hàng")
    final_qty = min(quantity, product.stock, MAX_QTY_PER_ITEM)
    if existing:
        existing.quantity = final_qty
        existing.unit_price = product.price
    else:
        db.add(CartProduct(cart_id=cart.id, product_id=product.id, quantity=final_qty, unit_price=product.price))
    db.commit()
    return serialize_cart(db, user, image_service)


def merge_guest_items(db: Session, user: User, incoming: list[tuple], image_service):
    if not incoming:
        return serialize_cart(db, user, image_service)
    cart = get_or_create_active_cart(db, user)
    existing_map = {
        line.product_id: line
        for line in db.query(CartProduct).filter(CartProduct.cart_id == cart.id).all()
    }
    product_ids = [pid for pid, _ in incoming]
    products = {
        p.id: p
        for p in db.query(Product).filter(Product.id.in_(product_ids)).all()
        if p.brand and p.is_active and p.price > 0 and p.stock > 0
    }
    for pid, qty in incoming:
        product = products.get(pid)
        if not product or qty <= 0:
            continue
        existing = existing_map.get(pid)
        target = min((existing.quantity if existing else 0) + qty, product.stock, MAX_QTY_PER_ITEM)
        if existing:
            existing.quantity = target
            existing.unit_price = product.price
        else:
            line = CartProduct(cart_id=cart.id, product_id=pid, quantity=target, unit_price=product.price)
            db.add(line)
            existing_map[pid] = line
    db.commit()
    return serialize_cart(db, user, image_service)


def clear_active_cart(db: Session, user: User):
    cart = db.query(Cart).filter(Cart.user_id == user.id, Cart.status == CartStatus.active).first()
    if cart:
        db.query(CartProduct).filter(CartProduct.cart_id == cart.id).delete(synchronize_session=False)
        db.commit()
