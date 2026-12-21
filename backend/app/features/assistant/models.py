from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from ...database import Base


class AssistantSettings(Base):
    __tablename__ = "shop_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    assistant_enabled: Mapped[bool] = mapped_column(Boolean)
    assistant_message: Mapped[str] = mapped_column(String(500))
    assistant_mode: Mapped[str] = mapped_column(String(12))
