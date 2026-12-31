"""add investigation citations

Revision ID: 3100f0bf603d
Revises: 56ad9c01de5a
Create Date: 2026-11-27 00:24:12.345377

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '3100f0bf603d'
down_revision: Union[str, Sequence[str], None] = '56ad9c01de5a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    """Add citations to investigations."""
    op.add_column(
        "investigations",
        sa.Column(
            "citations",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Remove citations from investigations."""
    op.drop_column("investigations", "citations")
