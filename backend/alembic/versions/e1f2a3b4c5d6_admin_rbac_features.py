"""admin rbac features: review replies and categories

Revision ID: e1f2a3b4c5d6
Revises: d9e0f1a2b3c4
Create Date: 2026-12-23 15:15:00.000000
"""

from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, Sequence[str], None] = "d9e0f1a2b3c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_CATEGORIES = [
    ("Điện thoại", "dien-thoai", 1),
    ("Laptop", "laptop", 2),
    ("Máy tính bảng", "may-tinh-bang", 3),
    ("Linh kiện PC", "linh-kien-pc", 4),
    ("Màn hình", "man-hinh", 5),
    ("Phụ kiện", "phu-kien", 6),
    ("Âm thanh", "am-thanh", 7),
    ("Đồng hồ", "dong-ho", 8),
]


def upgrade() -> None:
    op.add_column("product_reviews", sa.Column("reply_content", sa.String(length=1500), nullable=True))
    op.add_column("product_reviews", sa.Column("replied_by", sa.String(length=120), nullable=True))
    op.add_column("product_reviews", sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True))

    categories_table = op.create_table(
        "categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("slug", sa.String(length=140), nullable=False, unique=True),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.bulk_insert(
        categories_table,
        [
            {
                "id": uuid.uuid4(),
                "name": name,
                "slug": slug,
                "description": None,
                "sort_order": order,
                "is_active": True,
            }
            for name, slug, order in DEFAULT_CATEGORIES
        ],
    )


def downgrade() -> None:
    op.drop_table("categories")
    op.drop_column("product_reviews", "replied_at")
    op.drop_column("product_reviews", "replied_by")
    op.drop_column("product_reviews", "reply_content")
