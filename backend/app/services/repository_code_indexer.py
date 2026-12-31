
import hashlib
from pathlib import Path

from sqlalchemy.orm import Session

from app.reposentry_models import (
    CodeChunk,
    FunctionCall as FunctionCallModel,
    IndexedFile,
    Repository,
)
from app.services.call_graph_extractor import (
    extract_function_calls_with_status,
)
from app.services.code_chunker import chunk_source_code
from app.services.embedding_service import generate_embeddings


INDEX_VERSION = "ast_v2"

IGNORED_DIRECTORIES = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
}

SUPPORTED_EXTENSIONS = {
    ".py": "python",
}


def calculate_file_hash(source_code: str) -> str:
    """Return the SHA-256 hash of a file's decoded contents."""
    return hashlib.sha256(
        source_code.encode("utf-8")
    ).hexdigest()


def is_path_inside_scope(
    file_path: str,
    scope_prefix: str,
) -> bool:
    """Check whether a repository-relative path belongs to a scope."""
    if not scope_prefix:
        return True

    return (
        file_path == scope_prefix
        or file_path.startswith(scope_prefix + "/")
    )


def index_repository_code(
    db: Session,
    repository_id: int,
    repository_path: str,
    source_subdirectory: str | None = None,
) -> dict:
    """
    Incrementally index repository files using SHA-256 hashes.

    Unchanged files are skipped.
    Changed files have their old chunks and function calls replaced.
    Deleted tracked files are removed within the selected source scope.
    Invalid or unreadable files retain their previous indexed data.

    All database changes are committed in one transaction.
    """

    repository = db.get(Repository, repository_id)

    if repository is None:
        raise ValueError("Repository not found.")

    root = Path(repository_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository directory does not exist.")

    source_root = (
        (root / source_subdirectory).resolve()
        if source_subdirectory
        else root
    )

    if not source_root.is_relative_to(root):
        raise ValueError(
            "Source directory must be inside the repository."
        )

    if not source_root.is_dir():
        raise ValueError("Source directory does not exist.")

    scope_prefix = (
        source_root.relative_to(root).as_posix()
        if source_root != root
        else ""
    )

    # --------------------------------------------------
    # 1. Load existing file-tracking records once
    # --------------------------------------------------

    existing_indexed_files = (
        db.query(IndexedFile)
        .filter(
            IndexedFile.repository_id == repository_id,
            IndexedFile.index_version == INDEX_VERSION,
        )
        .all()
    )

    indexed_files_by_path = {
        record.file_path: record
        for record in existing_indexed_files
    }

    # Every eligible file discovered, including unreadable files.
    discovered_paths = set()

    # Successfully read and changed files.
    changed_files = {}

    candidate_chunks = []
    expected_calls_by_file = {}

    files_processed = 0
    files_skipped = 0
    files_changed = 0
    files_invalid = 0

    # --------------------------------------------------
    # 2. Discover files and detect changes
    # --------------------------------------------------

    for file_path in source_root.rglob("*"):
        if not file_path.is_file():
            continue

        relative_parts = file_path.relative_to(root).parts

        if any(
            part in IGNORED_DIRECTORIES
            for part in relative_parts
        ):
            continue

        language = SUPPORTED_EXTENSIONS.get(
            file_path.suffix.lower()
        )

        if language is None:
            continue

        relative_path = file_path.relative_to(root).as_posix()

        # Record presence before attempting to read.
        # An unreadable file must not be treated as deleted.
        discovered_paths.add(relative_path)

        try:
            source_code = file_path.read_text(
                encoding="utf-8",
                errors="replace",
            )
        except OSError:
            continue

        files_processed += 1

        current_hash = calculate_file_hash(source_code)

        existing_record = indexed_files_by_path.get(
            relative_path
        )

        # Skip files whose contents and index version are unchanged.
        if (
            existing_record is not None
            and existing_record.content_hash == current_hash
        ):
            files_skipped += 1
            continue

        # Validate Python before changing any existing indexed data.
        if language == "python":
            extracted_calls, parse_success = (
                extract_function_calls_with_status(source_code)
            )

            if not parse_success:
                files_invalid += 1
                continue

            expected_calls = {
                (
                    call.caller_name,
                    call.callee_name,
                    call.line_number,
                )
                for call in extracted_calls
            }

            expected_calls_by_file[relative_path] = expected_calls

        # A file is marked changed only after successful reading
        # and successful syntax validation.
        changed_files[relative_path] = current_hash
        files_changed += 1

        chunks = chunk_source_code(
            source_code=source_code,
            file_path=relative_path,
            structure_aware=(language == "python"),
        )

        for chunk in chunks:
            candidate_chunks.append(
                {
                    "file_path": chunk.file_path,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "language": language,
                    "content": chunk.content,
                    "content_hash": chunk.content_hash,
                    "symbol_name": chunk.symbol_name,
                    "symbol_type": chunk.symbol_type,
                }
            )

    # --------------------------------------------------
    # 3. Identify deleted tracked files within this scope
    # --------------------------------------------------

    deleted_paths = {
        path
        for path in indexed_files_by_path
        if (
            is_path_inside_scope(path, scope_prefix)
            and path not in discovered_paths
        )
    }

    # --------------------------------------------------
    # 4. Generate embeddings before database modifications
    # --------------------------------------------------

    embeddings_generated = 0

    if candidate_chunks:
        contents = [
            chunk["content"]
            for chunk in candidate_chunks
        ]

        embeddings = generate_embeddings(contents)

        if len(embeddings) != len(candidate_chunks):
            raise ValueError(
                "Embedding count does not match chunk count."
            )

        embeddings_generated = len(embeddings)

    # --------------------------------------------------
    # 5. Apply all database changes transactionally
    # --------------------------------------------------

    chunks_deleted = 0
    function_calls_deleted = 0
    files_deleted = 0

    try:
        paths_to_replace = set(changed_files) | deleted_paths

        # Remove old chunks for changed and deleted files.
        if paths_to_replace:
            chunks_deleted = (
                db.query(CodeChunk)
                .filter(
                    CodeChunk.repository_id == repository_id,
                    CodeChunk.file_path.in_(paths_to_replace),
                    CodeChunk.index_version == INDEX_VERSION,
                )
                .delete(synchronize_session=False)
            )

            # Remove old function calls for changed and deleted files.
            function_calls_deleted = (
                db.query(FunctionCallModel)
                .filter(
                    FunctionCallModel.repository_id == repository_id,
                    FunctionCallModel.file_path.in_(paths_to_replace),
                    FunctionCallModel.index_version == INDEX_VERSION,
                )
                .delete(synchronize_session=False)
            )

        # Insert newly generated chunks.
        for chunk_data, embedding in zip(
            candidate_chunks,
            embeddings if candidate_chunks else [],
        ):
            db.add(
                CodeChunk(
                    repository_id=repository_id,
                    **chunk_data,
                    embedding=embedding,
                    index_version=INDEX_VERSION,
                )
            )

        # Insert expected function calls for changed valid files.
        for relative_path, expected_calls in (
            expected_calls_by_file.items()
        ):
            for caller_name, callee_name, line_number in expected_calls:
                db.add(
                    FunctionCallModel(
                        repository_id=repository_id,
                        file_path=relative_path,
                        caller_name=caller_name,
                        callee_name=callee_name,
                        line_number=line_number,
                        index_version=INDEX_VERSION,
                    )
                )

        # Update tracking records for changed files.
        for relative_path, content_hash in changed_files.items():
            existing_record = indexed_files_by_path.get(
                relative_path
            )

            if existing_record is not None:
                existing_record.content_hash = content_hash
            else:
                db.add(
                    IndexedFile(
                        repository_id=repository_id,
                        file_path=relative_path,
                        content_hash=content_hash,
                        index_version=INDEX_VERSION,
                    )
                )

        # Remove tracking records for deleted files.
        for relative_path in deleted_paths:
            record = indexed_files_by_path[relative_path]
            db.delete(record)

        db.commit()

        files_deleted = len(deleted_paths)

    except Exception:
        db.rollback()
        raise

    # --------------------------------------------------
    # 6. Return indexing statistics
    # --------------------------------------------------

    return {
        "repository_id": repository_id,
        "files_processed": files_processed,
        "files_skipped": files_skipped,
        "files_changed": files_changed,
        "files_invalid": files_invalid,
        "files_deleted": files_deleted,
        "chunks_created": len(candidate_chunks),
        "chunks_deleted": chunks_deleted,
        "embeddings_generated": embeddings_generated,
        "function_calls_created": sum(
            len(calls)
            for calls in expected_calls_by_file.values()
        ),
        "function_calls_deleted": function_calls_deleted,
    }
