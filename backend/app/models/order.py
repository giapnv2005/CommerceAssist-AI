import enum

from ..database import Base
from sqlalchemy import Column, DateTime, Enum, ForeignKey, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.orm import relationship
import uuid
from sqlalchemy.dialects.postgresql import UUID

class OrderStatus(enum.Enum):
    pending = "pending"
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
    status = Column(Enum(OrderStatus, name="order_status"),  nullable=False, server_default=text("'pending'"))
    total_amount = Column(Numeric(10, 2), nullable=False)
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
