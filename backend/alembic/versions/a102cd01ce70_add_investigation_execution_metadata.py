"""add investigation execution metadata

Revision ID: a102cd01ce70
Revises: 3100f0bf603d
Create Date: 2026-11-27 21:03:41.301751

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a102cd01ce70'
down_revision: Union[str, Sequence[str], None] = '3100f0bf603d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'investigations',
        sa.Column('evidence_count', sa.Integer(), nullable=True)
    )
    op.add_column(
        'investigations',
        sa.Column(
            'execution_trace',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True
        )
    )
    op.add_column(
        'investigations',
        sa.Column(
            'verification_result',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('investigations', 'verification_result')
    op.drop_column('investigations', 'execution_trace')
    op.drop_column('investigations', 'evidence_count')