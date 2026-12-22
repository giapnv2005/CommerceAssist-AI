from sqlalchemy import func
from sqlalchemy.orm import Session

from ...models import Order, OrderProduct, Product
from ...models.order import OrderStatus
from .models import AuditLog


def record_audit(db: Session, actor, action: str, target_type: str, target_id, detail: dict | None = None):
    if actor is None:
        return
    db.add(
        AuditLog(
            actor_id=actor.id,
            actor_username=actor.username,
            action=action,
            target_type=target_type,
            target_id=str(target_id),
            detail=detail or {},
        )
    )


def build_dashboard_metrics(db: Session):
    base_orders = db.query(Order).filter(Order.currency == "VND", Order.request_id.is_not(None))
    status_rows = (
        base_orders.with_entities(Order.status, func.count(Order.id))
        .group_by(Order.status)
        .all()
    )
    by_status = {row[0].value: int(row[1]) for row in status_rows}
    total_orders = sum(by_status.values())
    revenue = (
        base_orders.filter(Order.status == OrderStatus.fulfilled)
        .with_entities(func.coalesce(func.sum(Order.total_amount), 0))
        .scalar()
    )
    pending_revenue = (
        base_orders.filter(Order.status.in_([OrderStatus.pending, OrderStatus.confirmed, OrderStatus.shipping]))
        .with_entities(func.coalesce(func.sum(Order.total_amount), 0))
        .scalar()
    )

    top_products = (
        db.query(
            Product.id,
            Product.title,
            Product.brand,
            func.coalesce(func.sum(OrderProduct.quantity), 0).label("units_sold"),
            func.coalesce(func.sum(OrderProduct.subtotal), 0).label("sales_amount"),
        )
        .join(OrderProduct, OrderProduct.product_id == Product.id)
        .join(Order, Order.id == OrderProduct.order_id)
        .filter(Order.currency == "VND", Order.status != OrderStatus.cancelled)
        .group_by(Product.id, Product.title, Product.brand)
        .order_by(func.sum(OrderProduct.quantity).desc())
        .limit(5)
        .all()
    )

    low_stock = (
        db.query(Product)
        .filter(Product.brand.is_not(None), Product.is_active.is_(True), Product.price > 0, Product.stock <= 5)
        .order_by(Product.stock.asc(), Product.title.asc())
        .limit(10)
        .all()
    )

    return {
        "total_orders": total_orders,
        "orders_by_status": by_status,
        "fulfilled_revenue": int(revenue or 0),
        "pipeline_revenue": int(pending_revenue or 0),
        "top_products": [
            {
                "id": str(row.id),
                "title": row.title,
                "brand": row.brand,
                "units_sold": int(row.units_sold),
                "sales_amount": int(row.sales_amount),
            }
            for row in top_products
        ],
        "low_stock_products": [
            {"id": str(p.id), "title": p.title, "brand": p.brand, "stock": p.stock, "price": int(p.price)}
            for p in low_stock
        ],
    }
