from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from ...database import Base


class Ticket(Base):
    __tablename__ = "support_tickets"
    id = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    message: Mapped[str] = mapped_column(String(2000))
    reply: Mapped[str | None] = mapped_column(String(2000))
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())
