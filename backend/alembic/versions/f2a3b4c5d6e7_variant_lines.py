"""Track selected SKUs on cart and order lines."""

from alembic import op
import sqlalchemy as sa

revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("cart_products", "order_products"):
        op.add_column(table, sa.Column("variant_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(f"fk_{table}_variant", table, "product_variants", ["variant_id"], ["id"])
    op.add_column("order_products", sa.Column("variant_name", sa.String(120)))
    op.add_column("order_products", sa.Column("variant_sku", sa.String(80)))


def downgrade():
    op.drop_column("order_products", "variant_sku")
    op.drop_column("order_products", "variant_name")
    for table in ("cart_products", "order_products"):
        op.drop_constraint(f"fk_{table}_variant", table, type_="foreignkey")
        op.drop_column(table, "variant_id")
