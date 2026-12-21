"""Electronics catalog, delivery details and support."""

import sqlalchemy as sa
from alembic import op

revision = "48a1f9e0b234"
down_revision = ("ae1b2c3d4e5", "03fd8136753c")
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("products", sa.Column("brand", sa.String(80)))
    op.add_column("products", sa.Column("description", sa.String(2000)))
    op.add_column("products", sa.Column("stock", sa.Integer(), nullable=False, server_default="0"))
    op.create_check_constraint("products_stock_nonnegative", "products", "stock >= 0")
    op.add_column("orders", sa.Column("recipient", sa.String(120)))
    op.add_column("orders", sa.Column("phone", sa.String(20)))
    op.add_column("orders", sa.Column("address", sa.String(500)))
    op.add_column("orders", sa.Column("request_id", sa.Uuid()))
    op.create_unique_constraint("orders_request_id_unique", "orders", ["request_id"])
    op.create_table(
        "shop_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assistant_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("assistant_message", sa.String(500), nullable=False, server_default="Bạn cần tìm sản phẩm nào?"),
    )
    op.execute("INSERT INTO shop_settings (id) VALUES (1)")
    op.create_table(
        "support_tickets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("message", sa.String(2000), nullable=False),
        sa.Column("reply", sa.String(2000)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table("support_tickets")
    op.drop_table("shop_settings")
    op.drop_constraint("orders_request_id_unique", "orders", type_="unique")
    for column in ("request_id", "address", "phone", "recipient"):
        op.drop_column("orders", column)
    op.drop_constraint("products_stock_nonnegative", "products", type_="check")
    for column in ("stock", "description", "brand"):
        op.drop_column("products", column)
