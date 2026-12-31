
from uuid import uuid4

import pytest
from git import Repo
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.reposentry_models import GitCommit, GitCommitFile
from app.services.git_persistence_service import save_git_history
from tests.test_repositories import register_and_login


@pytest.fixture
def temporary_git_repo(tmp_path):
    """Create a temporary Git repository containing one commit."""

    repo = Repo.init(tmp_path)

    with repo.config_writer() as config:
        config.set_value("user", "name", "Persistence Tester")
        config.set_value("user", "email", "persistence@test.local")

    source_file = tmp_path / "auth.py"
    source_file.write_text(
        "def authenticate(username):\n"
        "    return username is not None\n",
        encoding="utf-8",
    )

    repo.index.add(["auth.py"])
    repo.index.commit("Add authentication function")

    return str(tmp_path)


def create_test_repository(client):
    """Create a database repository using the existing API."""

    user = register_and_login(client)

    response = client.post(
        "/repositories",
        json={
            "name": f"GitPersistence-{uuid4().hex[:8]}",
            "provider": "github",
            "remote_url": "https://github.com/example/test",
            "default_branch": "main",
            "description": "Git persistence test",
        },
        headers=user["headers"],
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def test_saves_git_commits_and_changed_files(temporary_git_repo):
    with TestClient(app) as client:
        repository_id = create_test_repository(client)

    db = SessionLocal()

    try:
        result = save_git_history(
            db=db,
            repository_id=repository_id,
            repository_path=temporary_git_repo,
        )

        assert result["commits_processed"] == 1
        assert result["commits_inserted"] == 1
        assert result["commits_updated"] == 0
        assert result["files_saved"] == 1

        commit = (
            db.query(GitCommit)
            .filter(
                GitCommit.repository_id == repository_id
            )
            .one()
        )

        assert commit.message == "Add authentication function"

        changed_file = (
            db.query(GitCommitFile)
            .filter(
                GitCommitFile.commit_id == commit.id
            )
            .one()
        )

        assert changed_file.file_path == "auth.py"
        assert changed_file.change_type == "added"
        assert "authenticate" in changed_file.diff

    finally:
        db.close()


def test_repeated_scan_does_not_duplicate_commits(
    temporary_git_repo,
):
    with TestClient(app) as client:
        repository_id = create_test_repository(client)

    db = SessionLocal()

    try:
        first_result = save_git_history(
            db,
            repository_id,
            temporary_git_repo,
        )

        second_result = save_git_history(
            db,
            repository_id,
            temporary_git_repo,
        )

        assert first_result["commits_inserted"] == 1
        assert second_result["commits_inserted"] == 0
        assert second_result["commits_updated"] == 1

        commit_count = (
            db.query(GitCommit)
            .filter(
                GitCommit.repository_id == repository_id
            )
            .count()
        )

        file_count = (
            db.query(GitCommitFile)
            .join(
                GitCommit,
                GitCommitFile.commit_id == GitCommit.id,
            )
            .filter(
                GitCommit.repository_id == repository_id
            )
            .count()
        )

        assert commit_count == 1
        assert file_count == 1

    finally:
        db.close()


def test_rejects_nonexistent_repository_id(
    temporary_git_repo,
):
    db = SessionLocal()

    try:
        with pytest.raises(
            ValueError,
            match="not found",
        ):
            save_git_history(
                db=db,
                repository_id=999999999,
                repository_path=temporary_git_repo,
            )

    finally:
        db.close()
