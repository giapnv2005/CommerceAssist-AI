"""Phase 2 (P1): order lifecycle, sandbox payment, vouchers, addresses, chat history."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c8d9e0f1a2b3"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TYPE order_status ADD VALUE IF NOT EXISTS 'confirmed'")
    op.execute("ALTER TYPE order_status ADD VALUE IF NOT EXISTS 'shipping'")

    op.add_column("orders", sa.Column("payment_method", sa.String(20), nullable=False, server_default="cod"))
    op.add_column("orders", sa.Column("payment_status", sa.String(20), nullable=False, server_default="unpaid"))
    op.add_column("orders", sa.Column("shipping_fee", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("orders", sa.Column("discount_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("orders", sa.Column("voucher_code", sa.String(40), nullable=True))
    op.add_column("orders", sa.Column("tracking_code", sa.String(80), nullable=True))
    op.add_column("orders", sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("users", sa.Column("email", sa.String(255), nullable=True))
    op.create_unique_constraint("users_email_unique", "users", ["email"])

    op.create_table(
        "user_addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("label", sa.String(40), nullable=False, server_default="Nhà riêng"),
        sa.Column("recipient", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("address", sa.String(500), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "vouchers",
        sa.Column("code", sa.String(40), primary_key=True),
        sa.Column("discount_type", sa.String(16), nullable=False),
        sa.Column("discount_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("min_order_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("max_discount", sa.Numeric(14, 2), nullable=True),
        sa.Column("usage_limit", sa.Integer(), nullable=True),
        sa.Column("used_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.execute(
        """
        INSERT INTO vouchers (code, discount_type, discount_value, min_order_amount, max_discount, usage_limit, used_count, is_active)
        VALUES
            ('TECHNOVA5', 'percent', 5, 1000000, 500000, 1000, 0, true),
            ('GIAM200K', 'fixed', 200000, 3000000, NULL, 1000, 0, true)
        ON CONFLICT (code) DO NOTHING
        """
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("question", sa.String(500), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("product_ids", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("chat_messages")
    op.drop_table("vouchers")
    op.drop_table("user_addresses")
    op.drop_constraint("users_email_unique", "users", type_="unique")
    op.drop_column("users", "email")
    for col in ("paid_at", "tracking_code", "voucher_code", "discount_amount", "shipping_fee", "payment_status", "payment_method"):
        op.drop_column("orders", col)
