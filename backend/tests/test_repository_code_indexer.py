from app.reposentry_models import IndexedFile
from uuid import uuid4
import hashlib

import pytest

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.reposentry_models import CodeChunk, FunctionCall, Repository
from app.services.repository_code_indexer import index_repository_code
from tests.test_repositories import register_and_login


@pytest.fixture
def test_repository():
    """Create and clean up an isolated test repository."""

    with TestClient(app) as client:
        user = register_and_login(client)

        response = client.post(
            "/repositories",
            json={
                "name": f"IndexerTest-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/indexer-test",
                "default_branch": "main",
                "description": "Code indexer test",
            },
            headers=user["headers"],
        )

        assert response.status_code == 201, response.text
        repository_id = response.json()["id"]

    yield repository_id

    db = SessionLocal()

    try:
        db.query(CodeChunk).filter(
            CodeChunk.repository_id == repository_id
        ).delete(synchronize_session=False)

        db.query(FunctionCall).filter(
            FunctionCall.repository_id == repository_id
        ).delete(synchronize_session=False)

        db.query(IndexedFile).filter(
            IndexedFile.repository_id == repository_id
        ).delete(synchronize_session=False)

        db.query(Repository).filter(
            Repository.id == repository_id
        ).delete(synchronize_session=False)

        db.commit()
    finally:
        db.close()


def test_indexes_python_source_files(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_dir = tmp_path / "src" / "requests"
    source_dir.mkdir(parents=True)

    (source_dir / "auth.py").write_text(
        "def authenticate_user(token):\n"
        "    return token is not None\n",
        encoding="utf-8",
    )

    (source_dir / "README.md").write_text(
        "Documentation should not be indexed.",
        encoding="utf-8",
    )

    fake_embeddings = lambda texts: [
        [0.1] * 384 for _ in texts
    ]

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        fake_embeddings,
    )

    db = SessionLocal()

    try:
        result = index_repository_code(
            db=db,
            repository_id=test_repository,
            repository_path=str(tmp_path),
            source_subdirectory="src/requests",
        )

        assert result["files_processed"] == 1
        assert result["chunks_created"] == 1
        assert result["embeddings_generated"] == 1

        chunk = db.query(CodeChunk).filter(
            CodeChunk.repository_id == test_repository
        ).one()

        assert chunk.file_path == "src/requests/auth.py"
        assert chunk.language == "python"
        assert chunk.embedding is not None
        assert len(chunk.embedding) == 384

    finally:
        db.close()


def test_repeated_indexing_skips_duplicate_chunks(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_dir = tmp_path / "src"
    source_dir.mkdir()

    (source_dir / "auth.py").write_text(
        "def authenticate(token):\n"
        "    return bool(token)\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()

    try:
        first = index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        second = index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        assert first["chunks_created"] == 1
        assert second["chunks_created"] == 0
        assert second["files_skipped"] == 1

        count = db.query(CodeChunk).filter(
            CodeChunk.repository_id == test_repository
        ).count()

        assert count == 1

    finally:
        db.close()


def test_rejects_nonexistent_repository(tmp_path):
    db = SessionLocal()

    try:
        with pytest.raises(ValueError, match="not found"):
            index_repository_code(
                db,
                999999999,
                str(tmp_path),
            )
    finally:
        db.close()


def test_rejects_nonexistent_repository_directory(
    test_repository,
    tmp_path,
):
    db = SessionLocal()

    try:
        with pytest.raises(
            ValueError,
            match="directory does not exist",
        ):
            index_repository_code(
                db,
                test_repository,
                str(tmp_path / "missing"),
            )
    finally:
        db.close()


def test_rejects_source_directory_outside_repository(
    test_repository,
    tmp_path,
):
    outside_dir = tmp_path.parent / "outside_source"
    outside_dir.mkdir(exist_ok=True)

    db = SessionLocal()

    try:
        with pytest.raises(
            ValueError,
            match="inside the repository",
        ):
            index_repository_code(
                db,
                test_repository,
                str(tmp_path),
                source_subdirectory=str(outside_dir),
            )
    finally:
        db.close()

def test_removes_obsolete_function_calls(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_file = tmp_path / "auth.py"

    source_file.write_text(
        "def authenticate():\n"
        "    validate_token()\n"
        "    check_permissions()\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()

    try:
        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        source_file.write_text(
            "def authenticate():\n"
            "    validate_token()\n",
            encoding="utf-8",
        )

        result = index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        calls = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
            )
            .all()
        )

        callee_names = [call.callee_name for call in calls]

        assert "validate_token" in callee_names
        assert "check_permissions" not in callee_names
        assert result["function_calls_deleted"] == 2
        assert result["function_calls_created"] == 1

    finally:
        db.close()

def test_preserves_function_calls_for_invalid_python_file(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_file = tmp_path / "auth.py"

    source_file.write_text(
        "def authenticate():\n"
        "    validate_token()\n"
        "    check_permissions()\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()

    try:
        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        source_file.write_text(
            "def authenticate(\n"
            "    validate_token()\n",
            encoding="utf-8",
        )

        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        calls = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
                FunctionCall.file_path == "auth.py",
            )
            .all()
        )

        callee_names = [call.callee_name for call in calls]

        assert "validate_token" in callee_names
        assert "check_permissions" in callee_names
        assert len(calls) == 2

    finally:
        db.close()

def test_deletes_all_function_calls_when_valid_file_has_no_calls(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_file = tmp_path / "auth.py"

    source_file.write_text(
        "def authenticate():\n"
        "    validate_token()\n"
        "    check_permissions()\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()

    try:
        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        source_file.write_text(
            "def authenticate():\n"
            "    return True\n",
            encoding="utf-8",
        )

        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        calls = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
                FunctionCall.file_path == "auth.py",
            )
            .all()
        )

        assert len(calls) == 0

    finally:
        db.close()


def test_reconciliation_does_not_affect_other_files(
    test_repository,
    tmp_path,
    monkeypatch,
):
    auth_file = tmp_path / "auth.py"
    utils_file = tmp_path / "utils.py"

    auth_file.write_text(
        "def authenticate():\n"
        "    validate_token()\n",
        encoding="utf-8",
    )

    utils_file.write_text(
        "def calculate():\n"
        "    calculate_total()\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()

    try:
        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        auth_file.write_text(
            "def authenticate():\n"
            "    return True\n",
            encoding="utf-8",
        )

        index_repository_code(
            db,
            test_repository,
            str(tmp_path),
        )

        calls = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
            )
            .all()
        )

        auth_calls = [
            call for call in calls
            if call.file_path == "auth.py"
        ]

        utils_calls = [
            call for call in calls
            if call.file_path == "utils.py"
        ]

        assert len(auth_calls) == 0
        assert len(utils_calls) == 1
        assert utils_calls[0].callee_name == "calculate_total"

    finally:
        db.close()


def test_embedding_failure_preserves_existing_function_calls(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_file = tmp_path / "auth.py"

    original_source = """\
def authenticate():
    validate_token()
    check_permissions()
"""

    changed_source = """\
def authenticate():
    validate_token()
"""

    source_file.write_text(original_source, encoding="utf-8")

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()

    try:
        # Create the initial indexed state.
        index_repository_code(
            db=db,
            repository_id=test_repository,
            repository_path=str(tmp_path),
        )

        db.expire_all()

        original_chunk = (
            db.query(CodeChunk)
            .filter(
                CodeChunk.repository_id == test_repository,
                CodeChunk.file_path == "auth.py",
            )
            .one()
        )

        original_chunk_id = original_chunk.id
        original_chunk_content = original_chunk.content
        original_chunk_hash = original_chunk.content_hash

        original_calls = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
                FunctionCall.file_path == "auth.py",
            )
            .all()
        )

        original_call_values = {
            (
                call.caller_name,
                call.callee_name,
                call.line_number,
            )
            for call in original_calls
        }

        original_indexed_file = (
            db.query(IndexedFile)
            .filter(
                IndexedFile.repository_id == test_repository,
                IndexedFile.file_path == "auth.py",
            )
            .one()
        )

        original_file_hash = original_indexed_file.content_hash

        # Modify the source file.
        source_file.write_text(changed_source, encoding="utf-8")

        # Simulate embedding generation failure.
        def failing_embeddings(texts):
            raise RuntimeError("Simulated embedding failure")

        monkeypatch.setattr(
            "app.services.repository_code_indexer.generate_embeddings",
            failing_embeddings,
        )

        with pytest.raises(
            RuntimeError,
            match="Simulated embedding failure",
        ):
            index_repository_code(
                db=db,
                repository_id=test_repository,
                repository_path=str(tmp_path),
            )

        # Refresh database state after rollback.
        db.expire_all()

        # Verify the original chunk remains unchanged.
        preserved_chunk = (
            db.query(CodeChunk)
            .filter(
                CodeChunk.repository_id == test_repository,
                CodeChunk.file_path == "auth.py",
            )
            .one()
        )

        assert preserved_chunk.id == original_chunk_id
        assert preserved_chunk.content == original_chunk_content
        assert preserved_chunk.content_hash == original_chunk_hash

        # Verify the original function calls remain unchanged.
        preserved_calls = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
                FunctionCall.file_path == "auth.py",
            )
            .all()
        )

        preserved_call_values = {
            (
                call.caller_name,
                call.callee_name,
                call.line_number,
            )
            for call in preserved_calls
        }

        assert preserved_call_values == original_call_values

        # Verify the original file-tracking hash remains unchanged.
        preserved_indexed_file = (
            db.query(IndexedFile)
            .filter(
                IndexedFile.repository_id == test_repository,
                IndexedFile.file_path == "auth.py",
            )
            .one()
        )

        assert preserved_indexed_file.content_hash == original_file_hash

        changed_file_hash = hashlib.sha256(
            changed_source.encode("utf-8")
        ).hexdigest()

        assert original_file_hash != changed_file_hash

    finally:
        db.close()

def test_modified_file_replaces_chunks_calls_and_tracking_hash(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_file = tmp_path / "auth.py"
    original_source = (
        "def authenticate():\n"
        "    validate_token()\n"
        "    check_permissions()\n"
    )
    updated_source = (
        "def authenticate():\n"
        "    validate_token()\n"
        "    refresh_session()\n"
    )
    source_file.write_text(original_source, encoding="utf-8")

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()
    try:
        index_repository_code(db, test_repository, str(tmp_path))
        old_chunk_id = (
            db.query(CodeChunk)
            .filter(CodeChunk.repository_id == test_repository)
            .one()
            .id
        )

        source_file.write_text(updated_source, encoding="utf-8")
        result = index_repository_code(db, test_repository, str(tmp_path))
        db.expire_all()

        chunks = (
            db.query(CodeChunk)
            .filter(CodeChunk.repository_id == test_repository)
            .all()
        )
        calls = (
            db.query(FunctionCall)
            .filter(FunctionCall.repository_id == test_repository)
            .all()
        )
        indexed_file = (
            db.query(IndexedFile)
            .filter(
                IndexedFile.repository_id == test_repository,
                IndexedFile.file_path == "auth.py",
            )
            .one()
        )

        assert result["files_changed"] == 1
        assert result["chunks_deleted"] == 1
        assert result["chunks_created"] == 1
        assert len(chunks) == 1
        assert chunks[0].id != old_chunk_id
        assert {call.callee_name for call in calls} == {
            "validate_token",
            "refresh_session",
        }
        assert indexed_file.content_hash == hashlib.sha256(
            updated_source.encode("utf-8")
        ).hexdigest()
    finally:
        db.close()


def test_deleted_file_removes_chunks_calls_and_tracking_record(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_file = tmp_path / "auth.py"
    source_file.write_text(
        "def authenticate():\n"
        "    validate_token()\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()
    try:
        index_repository_code(db, test_repository, str(tmp_path))

        assert db.query(CodeChunk).filter(
            CodeChunk.repository_id == test_repository
        ).count() == 1
        assert db.query(FunctionCall).filter(
            FunctionCall.repository_id == test_repository
        ).count() == 1
        assert db.query(IndexedFile).filter(
            IndexedFile.repository_id == test_repository
        ).count() == 1

        source_file.unlink()
        result = index_repository_code(db, test_repository, str(tmp_path))
        db.expire_all()

        assert result["files_deleted"] == 1
        assert result["chunks_deleted"] == 1
        assert result["function_calls_deleted"] == 1
        assert db.query(CodeChunk).filter(
            CodeChunk.repository_id == test_repository
        ).count() == 0
        assert db.query(FunctionCall).filter(
            FunctionCall.repository_id == test_repository
        ).count() == 0
        assert db.query(IndexedFile).filter(
            IndexedFile.repository_id == test_repository
        ).count() == 0
    finally:
        db.close()


def test_scoped_indexing_preserves_tracking_outside_selected_directory(
    test_repository,
    tmp_path,
    monkeypatch,
):
    source_dir = tmp_path / "src"
    tests_dir = tmp_path / "tests"
    source_dir.mkdir()
    tests_dir.mkdir()

    source_file = source_dir / "auth.py"
    outside_file = tests_dir / "test_auth.py"
    source_file.write_text(
        "def authenticate():\n"
        "    validate_token()\n",
        encoding="utf-8",
    )
    outside_file.write_text(
        "def test_authenticate():\n"
        "    assert_authentication()\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.services.repository_code_indexer.generate_embeddings",
        lambda texts: [[0.1] * 384 for _ in texts],
    )

    db = SessionLocal()
    try:
        index_repository_code(db, test_repository, str(tmp_path))

        outside_tracking = (
            db.query(IndexedFile)
            .filter(
                IndexedFile.repository_id == test_repository,
                IndexedFile.file_path == "tests/test_auth.py",
            )
            .one()
        )
        outside_hash = outside_tracking.content_hash

        source_file.unlink()
        result = index_repository_code(
            db,
            test_repository,
            str(tmp_path),
            source_subdirectory="src",
        )
        db.expire_all()

        assert result["files_deleted"] == 1

        outside_tracking_after = (
            db.query(IndexedFile)
            .filter(
                IndexedFile.repository_id == test_repository,
                IndexedFile.file_path == "tests/test_auth.py",
            )
            .one()
        )
        assert outside_tracking_after.content_hash == outside_hash

        outside_call = (
            db.query(FunctionCall)
            .filter(
                FunctionCall.repository_id == test_repository,
                FunctionCall.file_path == "tests/test_auth.py",
            )
            .one()
        )
        assert outside_call.callee_name == "assert_authentication"

        assert db.query(IndexedFile).filter(
            IndexedFile.repository_id == test_repository,
            IndexedFile.file_path == "src/auth.py",
        ).count() == 0
    finally:
        db.close()
