
"""add indexed files tracking

Revision ID: 738d648891a9
Revises: c5b6485b1f41
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "738d648891a9"
down_revision: Union[str, Sequence[str], None] = "c5b6485b1f41"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "indexed_files",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("file_path", sa.String(length=1000), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "index_version",
            sa.String(length=30),
            server_default="ast_v2",
            nullable=False,
        ),
        sa.Column(
            "indexed_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "repository_id",
            "file_path",
            "index_version",
            name="uq_indexed_file_repository_path_version",
        ),
        if_not_exists=True,
    )

    op.create_index(
        "ix_indexed_files_id",
        "indexed_files",
        ["id"],
        unique=False,
        if_not_exists=True,
    )

    op.create_index(
        "ix_indexed_files_repository",
        "indexed_files",
        ["repository_id"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_indexed_files_repository",
        table_name="indexed_files",
        if_exists=True,
    )
    op.drop_index(
        "ix_indexed_files_id",
        table_name="indexed_files",
        if_exists=True,
    )
    op.drop_table("indexed_files", if_exists=True)
