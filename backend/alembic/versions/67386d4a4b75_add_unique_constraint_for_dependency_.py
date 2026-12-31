
"""add unique constraint for dependency findings

Revision ID: 67386d4a4b75
Revises: e22b35c59c00
Create Date: 2026-12-02 21:38:41.112431

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "67386d4a4b75"
down_revision: Union[str, Sequence[str], None] = "e22b35c59c00"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Prevent duplicate dependency vulnerability findings."""

    op.create_index(
        "uq_security_findings_dependency_identity",
        "security_findings",
        [
            "repository_id",
            "category",
            "title",
            "file_path",
        ],
        unique=True,
        postgresql_where=sa.text(
            "category = 'dependency_vulnerability'"
        ),
    )


def downgrade() -> None:
    """Remove dependency finding uniqueness protection."""

    op.drop_index(
        "uq_security_findings_dependency_identity",
        table_name="security_findings",
    )
