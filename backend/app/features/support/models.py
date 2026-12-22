from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from ...database import Base


class Ticket(Base):
    __tablename__ = "support_tickets"
    id = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    order_id = mapped_column(Uuid, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="open", default="open")
    message: Mapped[str] = mapped_column(String(2000))
    reply: Mapped[str | None] = mapped_column(String(2000))
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())


class TicketMessage(Base):
    __tablename__ = "support_ticket_messages"
    id = mapped_column(Uuid, primary_key=True, default=uuid4)
    ticket_id = mapped_column(Uuid, ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    sender_role: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(String(2000), nullable=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
