import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ...database import Base


class AssistantSettings(Base):
    __tablename__ = "shop_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    assistant_enabled: Mapped[bool] = mapped_column(Boolean)
    assistant_message: Mapped[str] = mapped_column(String(500))
    assistant_mode: Mapped[str] = mapped_column(String(12))


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question = Column(String(500), nullable=False)
    answer = Column(Text, nullable=False)
    product_ids = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"), default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
