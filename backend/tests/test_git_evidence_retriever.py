
from uuid import uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.services.git_persistence_service import save_git_history
from app.services.git_evidence_retriever import (
    retrieve_git_evidence,
)
from tests.test_repositories import register_and_login


from types import SimpleNamespace

from app.services.git_evidence_retriever import calculate_git_relevance
from git import Repo


def create_git_repository(tmp_path):
    repo = Repo.init(tmp_path)

    with repo.config_writer() as config:
        config.set_value("user", "name", "Evidence Tester")
        config.set_value("user", "email", "evidence@test.local")

    auth_file = tmp_path / "auth.py"
    auth_file.write_text(
        "def authenticate_user(username, token):\n"
        "    if not token:\n"
        "        return False\n"
        "    return validate_token(token)\n",
        encoding="utf-8",
    )

    repo.index.add(["auth.py"])
    repo.index.commit(
        "Add token validation to authentication"
    )

    return str(tmp_path)


def create_test_repository(client):
    user = register_and_login(client)

    response = client.post(
        "/repositories",
        json={
            "name": f"GitEvidence-{uuid4().hex[:8]}",
            "provider": "github",
            "remote_url": "https://github.com/example/evidence",
            "default_branch": "main",
            "description": "Git evidence retrieval test",
        },
        headers=user["headers"],
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def test_retrieves_matching_git_evidence(tmp_path):
    repository_path = create_git_repository(tmp_path)

    with TestClient(__import__("app.main", fromlist=["app"]).app) as client:
        repository_id = create_test_repository(client)

    db = SessionLocal()

    try:
        save_git_history(
            db=db,
            repository_id=repository_id,
            repository_path=repository_path,
        )

        evidence = retrieve_git_evidence(
            db=db,
            query_text="token validation authentication",
            repository_id=repository_id,
        )

        assert len(evidence) == 1

        result = evidence[0]

        assert result["evidence_type"] == "git_commit"
        assert result["commit_message"] == (
            "Add token validation to authentication"
        )
        assert result["file_path"] == "auth.py"
        assert result["change_type"] == "added"
        assert "validate_token" in result["diff"]

    finally:
        db.close()


def test_returns_empty_when_no_git_match(tmp_path):
    repository_path = create_git_repository(tmp_path)

    from app.main import app

    with TestClient(app) as client:
        repository_id = create_test_repository(client)

    db = SessionLocal()

    try:
        save_git_history(
            db=db,
            repository_id=repository_id,
            repository_path=repository_path,
        )

        evidence = retrieve_git_evidence(
            db=db,
            query_text="unrelated payment gateway",
            repository_id=repository_id,
        )

        assert evidence == []

    finally:
        db.close()


def test_rejects_invalid_top_k():
    db = SessionLocal()

    try:
        import pytest

        with pytest.raises(ValueError, match="at least 1"):
            retrieve_git_evidence(
                db=db,
                query_text="authentication",
                repository_id=1,
                top_k=0,
            )

    finally:
        db.close()


def test_git_relevance_rewards_commit_message_match():
    commit = SimpleNamespace(
        message="Fix authentication token validation",
        author_name="Developer",
    )

    changed_file = SimpleNamespace(
        file_path="app/auth.py",
        diff="+def validate_token(token):",
    )

    score = calculate_git_relevance(
        commit,
        changed_file,
        ["authentication", "token"],
    )

    assert score == 12.0


def test_git_relevance_rewards_file_path_match():
    commit = SimpleNamespace(
        message="Update validation logic",
        author_name="Developer",
    )

    changed_file = SimpleNamespace(
        file_path="app/authentication.py",
        diff="",
    )

    score = calculate_git_relevance(
        commit,
        changed_file,
        ["authentication"],
    )

    assert score == 4.0


def test_git_relevance_rewards_diff_match():
    commit = SimpleNamespace(
        message="Update module",
        author_name="Developer",
    )

    changed_file = SimpleNamespace(
        file_path="app/module.py",
        diff="+def authenticate_user():",
    )

    score = calculate_git_relevance(
        commit,
        changed_file,
        ["authenticate"],
    )

    assert score == 2.0


def test_git_relevance_handles_missing_changed_file():
    commit = SimpleNamespace(
        message="Update authentication",
        author_name="Developer",
    )

    score = calculate_git_relevance(
        commit,
        None,
        ["authentication"],
    )

    assert score == 5.0
