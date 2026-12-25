import uuid
from ..database import Base
from sqlalchemy import Column, DateTime, Numeric, ForeignKey, func, Integer, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

class CartProduct(Base):
    __tablename__ = "cart_products"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cart_id = Column(UUID(as_uuid=True), ForeignKey("carts.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(UUID(as_uuid=True), ForeignKey("products.id"), nullable=False)
    variant_id = Column(UUID(as_uuid=True), ForeignKey("product_variants.id"))
    quantity = Column(Integer, nullable=False, server_default=text("1"))
    unit_price = Column(Numeric(14, 2), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), server_onupdate=func.now(), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    cart = relationship("Cart", back_populates="cart_products")
    product = relationship("Product", back_populates="cart_products")
