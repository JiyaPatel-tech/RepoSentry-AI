
"""add code chunk symbol metadata

Revision ID: 3d8a1db8e4bd
Revises: f2f9380c0a24
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3d8a1db8e4bd'
down_revision: Union[str, Sequence[str], None] = 'f2f9380c0a24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'code_chunks',
        sa.Column('symbol_name', sa.String(length=500), nullable=True),
    )
    op.add_column(
        'code_chunks',
        sa.Column('symbol_type', sa.String(length=50), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('code_chunks', 'symbol_type')
    op.drop_column('code_chunks', 'symbol_name')
