import enum
import uuid

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from ..database import Base


class OrderStatus(enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    shipping = "shipping"
    paid = "paid"
    failed = "failed"
    cancelled = "cancelled"
    fulfilled = "fulfilled"


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("user_id", "request_id", name="orders_user_request_unique"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    cart_id = Column(UUID(as_uuid=True), ForeignKey("carts.id"), nullable=True)
    status = Column(Enum(OrderStatus, name="order_status"), nullable=False, server_default=text("'pending'"))
    total_amount = Column(Numeric(14, 2), nullable=False)
    shipping_fee = Column(Numeric(14, 2), nullable=False, server_default="0", default=0)
    discount_amount = Column(Numeric(14, 2), nullable=False, server_default="0", default=0)
    voucher_code = Column(String(40), nullable=True)
    payment_method = Column(String(20), nullable=False, server_default="cod", default="cod")
    payment_status = Column(String(20), nullable=False, server_default="unpaid", default="unpaid")
    tracking_code = Column(String(80), nullable=True)
    paid_at = Column(DateTime(timezone=True), nullable=True)
    currency = Column(String(length=3), nullable=False, server_default="USD")
    recipient = Column(String(120))
    phone = Column(String(20))
    address = Column(String(500))
    request_id = Column(UUID(as_uuid=True))
    stripe_checkout_session_id = Column(String(length=255), nullable=True)
    stripe_payment_intent_id = Column(String(length=255), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), server_onupdate=func.now(), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="orders")
    cart = relationship("Cart", back_populates="orders")
    order_products = relationship("OrderProduct", back_populates="order", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="order", cascade="all, delete-orphan")
