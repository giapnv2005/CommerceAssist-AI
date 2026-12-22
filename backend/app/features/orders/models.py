from sqlalchemy import Boolean, Column, DateTime, Integer, Numeric, String, text

from ...database import Base


class Voucher(Base):
    __tablename__ = "vouchers"

    code = Column(String(40), primary_key=True)
    discount_type = Column(String(16), nullable=False)
    discount_value = Column(Numeric(14, 2), nullable=False)
    min_order_amount = Column(Numeric(14, 2), nullable=False, server_default="0", default=0)
    max_discount = Column(Numeric(14, 2), nullable=True)
    usage_limit = Column(Integer, nullable=True)
    used_count = Column(Integer, nullable=False, server_default="0", default=0)
    is_active = Column(Boolean, nullable=False, server_default=text("true"), default=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
