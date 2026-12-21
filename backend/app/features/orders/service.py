from fastapi import HTTPException

from ...models import Order, OrderProduct, Product, User
from ...models.order import OrderStatus


def order_data(order):
    return {
        "id": order.id, "status": order.status.value, "total": int(order.total_amount),
        "created_at": order.created_at, "recipient": order.recipient, "address": order.address,
        "phone": order.phone,
        "items": [{"title": line.product.title, "quantity": line.quantity, "price": int(line.unit_price)}
                  for line in order.order_products],
    }


def checkout(db, user, data):
    db.query(User).filter(User.id == user.id).with_for_update().one()
    existing = db.query(Order).filter(Order.request_id == data.request_id, Order.user_id == user.id).first()
    if existing:
        return order_data(existing)
    order = Order(user_id=user.id, request_id=data.request_id, currency="VND", recipient=data.recipient,
                  phone=data.phone, address=data.address, total_amount=0)
    quantities = {}
    for item in data.items:
        quantities[item.id] = quantities.get(item.id, 0) + item.quantity
        if quantities[item.id] > 20:
            raise HTTPException(422, "Tối đa 20 sản phẩm mỗi mã")
    products = db.query(Product).filter(Product.id.in_(quantities)).order_by(Product.id).with_for_update().all()
    if len(products) != len(quantities):
        raise HTTPException(409, "Có sản phẩm không còn bán")
    for product in products:
        quantity = quantities[product.id]
        if not product.brand or not product.is_active or product.price <= 0 or product.stock < quantity:
            raise HTTPException(409, f"{product.title} không đủ tồn kho")
        product.stock -= quantity
        subtotal = product.price * quantity
        order.total_amount += subtotal
        order.order_products.append(OrderProduct(product=product, quantity=quantity,
                                                 unit_price=product.price, subtotal=subtotal))
    if order.total_amount > 99_999_999:
        raise HTTPException(422, "Đơn hàng vượt quá 99.999.999 ₫")
    db.add(order)
    db.commit()
    return order_data(order)


def change_status(db, order, target, allowed):
    if order.status == target:
        return order_data(order)
    if order.status not in allowed:
        raise HTTPException(409, "Đơn không thể chuyển sang trạng thái này")
    if target == OrderStatus.cancelled:
        quantities = {line.product_id: line.quantity for line in order.order_products}
        products = db.query(Product).filter(Product.id.in_(quantities)).order_by(Product.id).with_for_update().all()
        for product in products:
            product.stock += quantities[product.id]
    order.status = target
    db.commit()
    return order_data(order)
