"""add claim verification result

Revision ID: e22b35c59c00
Revises: a102cd01ce70
Create Date: 2026-11-27 22:44:22.835443

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e22b35c59c00'
down_revision: Union[str, Sequence[str], None] = 'a102cd01ce70'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'investigations',
        sa.Column(
            'claim_verification_result',
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column('investigations', 'claim_verification_result')