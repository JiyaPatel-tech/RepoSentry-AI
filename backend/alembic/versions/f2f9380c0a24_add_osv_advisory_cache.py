
"""add osv advisory cache

Revision ID: f2f9380c0a24
Revises: c7c2c6a6e899
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "f2f9380c0a24"
down_revision: Union[str, Sequence[str], None] = "c7c2c6a6e899"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "osv_advisory_cache",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("advisory_id", sa.String(200), nullable=False, unique=True),
        sa.Column("advisory_data", postgresql.JSONB(), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_osv_advisory_cache_id",
        "osv_advisory_cache",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_osv_advisory_cache_expires_at",
        "osv_advisory_cache",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_osv_advisory_cache_expires_at",
        table_name="osv_advisory_cache",
    )
    op.drop_index(
        "ix_osv_advisory_cache_id",
        table_name="osv_advisory_cache",
    )
    op.drop_table("osv_advisory_cache")
