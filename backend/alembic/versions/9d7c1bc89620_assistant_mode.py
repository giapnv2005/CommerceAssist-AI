"""Assistant mode settings and customer-scoped checkout idempotency."""

import sqlalchemy as sa
from alembic import op

revision = "9d7c1bc89620"
down_revision = "48a1f9e0b234"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("shop_settings", sa.Column("assistant_mode", sa.String(12), nullable=False, server_default="catalog"))
    op.create_check_constraint("shop_assistant_mode", "shop_settings", "assistant_mode IN ('catalog', 'ollama')")
    op.drop_constraint("orders_request_id_unique", "orders", type_="unique")
    op.create_unique_constraint("orders_user_request_unique", "orders", ["user_id", "request_id"])


def downgrade():
    op.drop_constraint("orders_user_request_unique", "orders", type_="unique")
    op.create_unique_constraint("orders_request_id_unique", "orders", ["request_id"])
    op.drop_constraint("shop_assistant_mode", "shop_settings", type_="check")
    op.drop_column("shop_settings", "assistant_mode")
