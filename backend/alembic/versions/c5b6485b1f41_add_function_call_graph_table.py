"""add function call graph table

Revision ID: c5b6485b1f41
Revises: 67386d4a4b75
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c5b6485b1f41"
down_revision: Union[str, Sequence[str], None] = "67386d4a4b75"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "function_calls",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("file_path", sa.String(length=1000), nullable=False),
        sa.Column("caller_name", sa.String(length=500), nullable=False),
        sa.Column("callee_name", sa.String(length=500), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column(
            "index_version",
            sa.String(length=30),
            server_default="ast_v2",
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
            "caller_name",
            "callee_name",
            "line_number",
            "index_version",
            name="uq_function_call_location_version",
        ),
    )

    op.create_index(
        "ix_function_calls_id",
        "function_calls",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_function_calls_repository_caller",
        "function_calls",
        ["repository_id", "caller_name", "index_version"],
        unique=False,
    )
    op.create_index(
        "ix_function_calls_repository_callee",
        "function_calls",
        ["repository_id", "callee_name", "index_version"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_function_calls_repository_callee",
        table_name="function_calls",
    )
    op.drop_index(
        "ix_function_calls_repository_caller",
        table_name="function_calls",
    )
    op.drop_index("ix_function_calls_id", table_name="function_calls")
    op.drop_table("function_calls")
