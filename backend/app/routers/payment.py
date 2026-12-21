from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request, status, Depends
import os
from pydantic import BaseModel, Field
from uuid import UUID
import stripe
from decimal import Decimal
from sqlalchemy.orm import Session
from ..extensions import limiter
from ..database.db import get_db
from ..features.accounts.access import require_customer
from ..models.user import User
from ..models.order import Order
from ..models.order_product import OrderProduct
from ..models.product import Product
from ..models.cart import Cart, CartStatus
from ..models.cart_product import CartProduct
from fastapi import Header, Response

router = APIRouter(
    prefix="/payment",
    tags=["payment"],
)

load_dotenv()

stripe.api_key = os.environ.get("STRIPE_API_KEY")

class CartItem(BaseModel):
    product_id: UUID
    name: str
    amount: float
    quantity: int = Field(ge=1, le=20)
    
class CreateCheckoutRequest(BaseModel):
    items: list[CartItem] = Field(min_length=1, max_length=50)
    success_url: str
    cancel_url: str

@router.post("/checkout", status_code=status.HTTP_200_OK)
@limiter.limit("5/minute")
async def create_checkout(
    request: Request,
    payload: CreateCheckoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_customer),
):

    if not stripe.api_key or not os.environ.get("STRIPE_WEBHOOK_SECRET"):
        raise HTTPException(503, "Stripe is not configured")

    itemsToBuy = []
    order_lines = []
    total = Decimal("0.00")

    for it in payload.items:
        product = db.query(Product).filter(Product.id == it.product_id, Product.is_active.is_(True),
                                           Product.brand.is_(None)).first()
        if product is None:
            raise HTTPException(404, "Product unavailable for this payment method")
        cents = int(product.price * 100)
        if cents < 50:
            raise HTTPException(400, "amount too small")

        itemsToBuy.append({
            "price_data": {
                "currency": "usd",
                "unit_amount": cents,
                "product_data": {"name": product.title},
            },
            "quantity": it.quantity,
        })

        subtotal = product.price * it.quantity
        total += subtotal
        order_lines.append(OrderProduct(product_id=product.id, quantity=it.quantity,
                                        unit_price=product.price, subtotal=subtotal))

    try:
        order = Order(user_id=current_user.id, total_amount=total, currency="USD")
        db.add(order)
        db.flush()

        order.order_products.extend(order_lines)

        db.commit()
    except Exception as e:
        db.rollback()
        raise

    try:
        success_url = payload.success_url or ""
        if "{CHECKOUT_SESSION_ID}" not in success_url:
            sep = "&" if "?" in success_url else "?"
            success_url = f"{success_url}{sep}session_id={{CHECKOUT_SESSION_ID}}"

        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            mode="payment",
            line_items=itemsToBuy,
            success_url=success_url,
            cancel_url=payload.cancel_url,
            metadata={"order_id": str(order.id)},
        )

        order.stripe_checkout_session_id = session.id
        db.add(order)
        db.commit()

        return {"url": session.url}
    except Exception as e:
        try:
            order.status = "failed"
            db.add(order)
            db.commit()
        except Exception:
            db.rollback()
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create Stripe session")


def _metadata_get(obj, key):
    if obj is None:
        return None
    try:
        return obj.get(key)
    except Exception:
        pass
    try:
        return obj[key]
    except Exception:
        pass
    try:
        return dict(obj).get(key)
    except Exception:
        return None


@router.get("/session/{session_id}")
async def get_session_status(session_id: str, db: Session = Depends(get_db),
                             current_user: User = Depends(require_customer)):
    order = db.query(Order).filter(Order.stripe_checkout_session_id == session_id, Order.user_id == current_user.id).first()
    if order is None:
        raise HTTPException(404, "Session not found")
    try:
        sess = stripe.checkout.Session.retrieve(session_id, expand=["payment_intent"])
    except Exception:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")

    items = []
    for line in order.order_products:
        items.append({
            "product_id": line.product_id,
            "product_name": line.product.title,
            "quantity": line.quantity,
            "unit_price": float(line.unit_price),
            "subtotal": float(line.subtotal),
        })

    return {
        "session_id": session_id,
        "payment_status": getattr(sess, "payment_status", None),
        "payment_intent": getattr(sess, "payment_intent", None),
        "order_id": str(order.id) if order else None,
        "order_status": order.status if order else None,
        "order_total": float(order.total_amount) if order else None,
        "order_currency": order.currency if order else None,
        "items": items,
    }


@router.post("/webhook")
async def stripe_webhook(request: Request, response: Response, db: Session = Depends(get_db), stripe_signature: str | None = Header(None)):
    payload = await request.body()
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET")
    if not webhook_secret:
        raise HTTPException(503, "Stripe webhook is not configured")
    try:
        event = stripe.Webhook.construct_event(payload, stripe_signature, webhook_secret)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "Invalid Stripe webhook")

    typ = event.type
    data = event.data.object

    if typ == "checkout.session.completed":
        session = data
        order_id = _metadata_get(getattr(session, "metadata", None), "order_id")
        payment_intent = session.payment_intent if hasattr(session, "payment_intent") else None
        if order_id:
            order = db.query(Order).filter(Order.id == order_id, Order.stripe_checkout_session_id == session.id,
                                           Order.currency == "USD").first()
            if order:
                order.status = "paid"
                if payment_intent:
                    order.stripe_payment_intent_id = payment_intent
                db.add(order)
                db.commit()
                try:
                    cart = db.query(Cart).filter(Cart.user_id == order.user_id, Cart.status == CartStatus.active).first()
                    if cart:
                        db.query(CartProduct).filter(CartProduct.cart_id == cart.id).delete(synchronize_session=False)
                        cart.status = CartStatus.checked_out
                        db.add(cart)
                        db.commit()
                except Exception:
                    db.rollback()

    return {"received": True}
