
"""add code chunk index version

Revision ID: 56ad9c01de5a
Revises: 3d8a1db8e4bd
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "56ad9c01de5a"
down_revision: Union[str, Sequence[str], None] = "3d8a1db8e4bd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing records receive the legacy generation.
    op.add_column(
        "code_chunks",
        sa.Column(
            "index_version",
            sa.String(length=30),
            nullable=False,
            server_default="legacy",
        ),
    )

    # Replace the old uniqueness constraint.
    op.drop_constraint(
        "uq_code_chunk_location_hash",
        "code_chunks",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_code_chunk_location_hash_version",
        "code_chunks",
        [
            "repository_id",
            "file_path",
            "start_line",
            "end_line",
            "content_hash",
            "index_version",
        ],
    )


def downgrade() -> None:
    # Prevent an unsafe downgrade if multiple generations
    # contain the same chunk identity.
    connection = op.get_bind()

    duplicate = connection.execute(
        sa.text("""
            SELECT 1
            FROM code_chunks
            GROUP BY
                repository_id,
                file_path,
                start_line,
                end_line,
                content_hash
            HAVING COUNT(*) > 1
            LIMIT 1
        """)
    ).first()

    if duplicate:
        raise RuntimeError(
            "Cannot downgrade: multiple index generations "
            "contain duplicate chunk identities."
        )

    op.drop_constraint(
        "uq_code_chunk_location_hash_version",
        "code_chunks",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_code_chunk_location_hash",
        "code_chunks",
        [
            "repository_id",
            "file_path",
            "start_line",
            "end_line",
            "content_hash",
        ],
    )

    op.drop_column("code_chunks", "index_version")
