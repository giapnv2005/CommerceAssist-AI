from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from ...models import Order, OrderProduct, Product
from ...models.order import OrderStatus
from ..catalog.models import ProductVariant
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


def build_dashboard_metrics(db: Session, include_revenue: bool = False):
    base_orders = db.query(Order).filter(Order.currency == "VND", Order.request_id.is_not(None))
    status_rows = (
        base_orders.with_entities(Order.status, func.count(Order.id))
        .group_by(Order.status)
        .all()
    )
    by_status = {row[0].value: int(row[1]) for row in status_rows}
    total_orders = sum(by_status.values())

    stock = func.coalesce(ProductVariant.stock, Product.stock)
    low_stock = (
        db.query(Product, ProductVariant)
        .outerjoin(ProductVariant, (ProductVariant.product_id == Product.id) & ProductVariant.is_active.is_(True))
        .filter(Product.brand.is_not(None), Product.is_active.is_(True),
                func.coalesce(ProductVariant.price, Product.price) > 0, stock <= 5)
        .order_by(stock.asc(), Product.title.asc(), ProductVariant.id)
        .limit(10)
        .all()
    )

    payload: dict = {
        "total_orders": total_orders,
        "orders_by_status": by_status,
        "low_stock_products": [
            {
                "id": str(p.id), "brand": p.brand,
                "title": f"{p.title} · {v.name} ({v.sku})" if v else p.title,
                "stock": v.stock if v else p.stock, "variant_id": v.id if v else None,
            }
            for p, v in low_stock
        ],
    }

    if not include_revenue:
        return payload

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

    payload["fulfilled_revenue"] = int(revenue or 0)
    payload["pipeline_revenue"] = int(pending_revenue or 0)
    payload["top_products"] = [
        {
            "id": str(row.id),
            "title": row.title,
            "brand": row.brand,
            "units_sold": int(row.units_sold),
            "sales_amount": int(row.sales_amount),
        }
        for row in top_products
    ]
    return payload


def build_revenue_report(db: Session, days: int = 30):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    base_orders = db.query(Order).filter(
        Order.currency == "VND",
        Order.request_id.is_not(None),
        Order.created_at >= since,
    )
    fulfilled = (
        base_orders.filter(Order.status == OrderStatus.fulfilled)
        .with_entities(func.coalesce(func.sum(Order.total_amount), 0), func.count(Order.id))
        .first()
    )
    pipeline = (
        base_orders.filter(Order.status.in_([OrderStatus.pending, OrderStatus.confirmed, OrderStatus.shipping]))
        .with_entities(func.coalesce(func.sum(Order.total_amount), 0), func.count(Order.id))
        .first()
    )
    cancelled_count = base_orders.filter(Order.status == OrderStatus.cancelled).count()

    day_expr = func.date_trunc("day", Order.created_at)
    daily_rows = (
        base_orders.filter(Order.status == OrderStatus.fulfilled)
        .with_entities(
            day_expr.label("day"),
            func.count(Order.id).label("orders"),
            func.coalesce(func.sum(Order.total_amount), 0).label("revenue"),
        )
        .group_by(day_expr)
        .order_by(day_expr.desc())
        .all()
    )

    return {
        "days": days,
        "fulfilled_revenue": int(fulfilled[0] or 0) if fulfilled else 0,
        "fulfilled_orders": int(fulfilled[1] or 0) if fulfilled else 0,
        "pipeline_revenue": int(pipeline[0] or 0) if pipeline else 0,
        "pipeline_orders": int(pipeline[1] or 0) if pipeline else 0,
        "cancelled_orders": int(cancelled_count),
        "daily": [
            {
                "date": row.day.date().isoformat() if row.day else "",
                "orders": int(row.orders),
                "revenue": int(row.revenue or 0),
            }
            for row in daily_rows
        ],
    }
