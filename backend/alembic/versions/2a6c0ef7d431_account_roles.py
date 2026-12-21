"""Enforce account roles and unique login names."""

import sqlalchemy as sa
from alembic import op

revision = "2a6c0ef7d431"
down_revision = "9d7c1bc89620"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("UPDATE users SET role = 'customer' WHERE role IS NULL OR role NOT IN ('customer', 'staff', 'admin')")
    op.create_check_constraint("users_account_role", "users", "role IN ('customer', 'staff', 'admin')")
    op.alter_column("users", "role", existing_type=sa.String(), nullable=False, server_default="customer")
    op.create_unique_constraint("users_username_unique", "users", ["username"])


def downgrade():
    op.drop_constraint("users_username_unique", "users", type_="unique")
    op.alter_column("users", "role", existing_type=sa.String(), nullable=True, server_default=None)
    op.drop_constraint("users_account_role", "users", type_="check")
