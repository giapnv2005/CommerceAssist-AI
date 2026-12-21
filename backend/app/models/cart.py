import enum
import uuid
from ..database import Base
from sqlalchemy import Column, DateTime, Enum, ForeignKey, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

class CartStatus(enum.Enum):
    active = "active"
    checked_out = "checked_out"
    abandoned = "abandoned"

class Cart(Base):
    __tablename__ = "carts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    status = Column(
        Enum(CartStatus, name="cart_status"),
        nullable=False,
        server_default=text("'active'"),
    )
    updated_at = Column(DateTime(timezone=True),server_default=func.now(),server_onupdate=func.now(),nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="carts")
    cart_products = relationship("CartProduct", back_populates="cart", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="cart")