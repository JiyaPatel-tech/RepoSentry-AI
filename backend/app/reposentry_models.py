
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    provider: Mapped[str] = mapped_column(
        String(30), nullable=False, default="github"
    )
    remote_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    default_branch: Mapped[str] = mapped_column(
        String(150), nullable=False, default="main"
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending"
    )
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class CodeChunk(Base):
    __tablename__ = "code_chunks"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )
    start_line: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    end_line: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    language: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unknown"
    )
    content: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    symbol_name: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    symbol_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    index_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="legacy",
        server_default="legacy",
    )
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(384), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "file_path",
            "start_line",
            "end_line",
            "content_hash",
            "index_version",
            name="uq_code_chunk_location_hash_version",
        ),
        Index(
            "ix_code_chunks_repository_file",
            "repository_id",
            "file_path",
        ),
        Index(
            "ix_code_chunks_repository_id",
            "repository_id",
        ),
    )


class SecurityFinding(Base):
    __tablename__ = "security_findings"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium"
    )
    category: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    file_path: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )
    start_line: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    end_line: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    evidence: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="open"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    __table_args__ = (
        Index(
            "uq_security_findings_dependency_identity",
            "repository_id",
            "category",
            "title",
            "file_path",
            unique=True,
            postgresql_where=text(
                "category = 'dependency_vulnerability'"
            ),
        ),
    )


class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    question: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending"
    )
    answer: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    citations: Mapped[list[dict] | None] = mapped_column(
        JSONB, nullable=True
    )
    evidence_count: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    execution_trace: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True
    )
    verification_result: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )
    claim_verification_result: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class GitCommit(Base):
    __tablename__ = "git_commits"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    commit_hash: Mapped[str] = mapped_column(
        String(40), nullable=False
    )
    short_hash: Mapped[str] = mapped_column(
        String(12), nullable=False
    )
    author_name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    author_email: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    message: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    committed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "commit_hash",
            name="uq_git_commit_repository_hash",
        ),
        Index(
            "ix_git_commits_repository_date",
            "repository_id",
            "committed_at",
        ),
    )


class GitCommitFile(Base):
    __tablename__ = "git_commit_files"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    commit_id: Mapped[int] = mapped_column(
        ForeignKey("git_commits.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_path: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )
    old_file_path: Mapped[str | None] = mapped_column(
        String(1000), nullable=True
    )
    new_file_path: Mapped[str | None] = mapped_column(
        String(1000), nullable=True
    )
    change_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )
    diff: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )


class RepositoryDependency(Base):
    __tablename__ = "repository_dependencies"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    ecosystem: Mapped[str] = mapped_column(
        String(30), nullable=False
    )
    version_constraint: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    resolved_version: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    manifest_path: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="runtime"
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "ecosystem",
            "name",
            "manifest_path",
            name="uq_repository_dependency_manifest",
        ),
        Index(
            "ix_repository_dependencies_repository",
            "repository_id",
        ),
    )


class OSVAdvisoryCache(Base):
    __tablename__ = "osv_advisory_cache"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    advisory_id: Mapped[str] = mapped_column(
        String(200), nullable=False, unique=True
    )
    advisory_data: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )


class FunctionCall(Base):
    __tablename__ = "function_calls"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )
    caller_name: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    callee_name: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    line_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    index_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ast_v2",
        server_default="ast_v2",
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "file_path",
            "caller_name",
            "callee_name",
            "line_number",
            "index_version",
            name="uq_function_call_location_version",
        ),
        Index(
            "ix_function_calls_repository_caller",
            "repository_id",
            "caller_name",
            "index_version",
        ),
        Index(
            "ix_function_calls_repository_callee",
            "repository_id",
            "callee_name",
            "index_version",
        ),
    )


class IndexedFile(Base):
    __tablename__ = "indexed_files"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    index_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="ast_v2",
        server_default="ast_v2",
    )
    indexed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "file_path",
            "index_version",
            name="uq_indexed_file_repository_path_version",
        ),
        Index(
            "ix_indexed_files_repository",
            "repository_id",
        ),
    )