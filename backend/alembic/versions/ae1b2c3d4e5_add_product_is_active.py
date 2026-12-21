"""add product is_active

Revision ID: ae1b2c3d4e5
Revises: c2a0a84a39a5
Create Date: 2026-07-03 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'ae1b2c3d4e5'
down_revision = 'c2a0a84a39a5'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('products', sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False))


def downgrade():
    op.drop_column('products', 'is_active')
