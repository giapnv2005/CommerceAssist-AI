"""Widen money columns to Numeric(14, 2) for high-value VND orders."""

import sqlalchemy as sa
from alembic import op

revision = "b7c8d9e0f1a2"
down_revision = "a6f8618ad42a"
branch_labels = None
depends_on = None


def upgrade():
    for table, column, nullable in (
        ("products", "price", False),
        ("orders", "total_amount", False),
        ("order_products", "unit_price", False),
        ("order_products", "subtotal", False),
        ("cart_products", "unit_price", True),
    ):
        op.alter_column(
            table,
            column,
            existing_type=sa.Numeric(10, 2),
            type_=sa.Numeric(14, 2),
            existing_nullable=nullable,
        )


def downgrade():
    for table, column, nullable in (
        ("cart_products", "unit_price", True),
        ("order_products", "subtotal", False),
        ("order_products", "unit_price", False),
        ("orders", "total_amount", False),
        ("products", "price", False),
    ):
        op.alter_column(
            table,
            column,
            existing_type=sa.Numeric(14, 2),
            type_=sa.Numeric(10, 2),
            existing_nullable=nullable,
        )
