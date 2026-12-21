"""Separate collected reference prices from TechNova selling prices."""

import sqlalchemy as sa
from alembic import op

revision = "a6f8618ad42a"
down_revision = "3e0ccda09851"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("products", sa.Column("reference_price", sa.Numeric(12, 2)))
    op.add_column("products", sa.Column("reference_currency", sa.String(3)))
    op.add_column("products", sa.Column("source_name", sa.String(100)))
    op.add_column("products", sa.Column("model_code", sa.String(255)))
    op.create_check_constraint("product_reference_price", "products",
                               "reference_price IS NULL OR (reference_price > 0 AND reference_currency IN ('VND', 'USD') AND reference_currency IS NOT NULL)")


def downgrade():
    op.drop_constraint("product_reference_price", "products", type_="check")
    for column in ("model_code", "source_name", "reference_currency", "reference_price"):
        op.drop_column("products", column)
