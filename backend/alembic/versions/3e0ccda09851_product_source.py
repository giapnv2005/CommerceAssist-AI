"""Track references and technical specifications for imported products."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "3e0ccda09851"
down_revision = "2a6c0ef7d431"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("products", sa.Column("source_url", sa.String(500)))
    op.add_column("products", sa.Column("source_image_url", sa.String(1000)))
    op.add_column("products", sa.Column("source_synced_at", sa.DateTime(timezone=True)))
    op.add_column("products", sa.Column("specifications", JSONB()))
    op.create_unique_constraint("products_source_url_unique", "products", ["source_url"])


def downgrade():
    op.drop_constraint("products_source_url_unique", "products", type_="unique")
    for column in ("specifications", "source_synced_at", "source_image_url", "source_url"):
        op.drop_column("products", column)
