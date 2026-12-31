
import pytest
from git import Repo

from app.services.git_history_service import extract_commit_history


@pytest.fixture
def git_repo(tmp_path):
    """Create a temporary Git repository with two commits."""
    repo = Repo.init(tmp_path)

    with repo.config_writer() as config:
        config.set_value("user", "name", "RepoSentry Tester")
        config.set_value("user", "email", "tester@reposentry.local")

    auth_file = tmp_path / "auth.py"

    # First commit: add authentication
    auth_file.write_text(
        "def authenticate_user(username):\n"
        "    return username is not None\n",
        encoding="utf-8",
    )

    repo.index.add(["auth.py"])
    first_commit = repo.index.commit("Add basic authentication")

    # Second commit: modify authentication
    auth_file.write_text(
        "def authenticate_user(username, token):\n"
        "    if not username or not token:\n"
        "        return False\n"
        "\n"
        "    return validate_token(token)\n",
        encoding="utf-8",
    )

    repo.index.add(["auth.py"])
    second_commit = repo.index.commit(
        "Add token validation to authentication"
    )

    return tmp_path, first_commit, second_commit


def test_extracts_multiple_commits(git_repo):
    path, first_commit, second_commit = git_repo

    history = extract_commit_history(str(path))

    assert len(history) == 2
    assert history[0]["commit_hash"] == second_commit.hexsha
    assert history[1]["commit_hash"] == first_commit.hexsha


def test_extracts_modified_file_diff(git_repo):
    path, _, _ = git_repo

    history = extract_commit_history(str(path))

    latest_commit = history[0]
    changed_file = latest_commit["changed_files"][0]

    assert changed_file["file_path"] == "auth.py"
    assert changed_file["change_type"] == "modified"
    assert "-def authenticate_user(username):" in changed_file["diff"]
    assert "+def authenticate_user(username, token):" in changed_file["diff"]


def test_extracts_initial_commit_as_added_file(git_repo):
    path, _, _ = git_repo

    history = extract_commit_history(str(path))

    initial_commit = history[1]
    changed_file = initial_commit["changed_files"][0]

    assert changed_file["change_type"] == "added"
    assert changed_file["old_file_path"] is None
    assert changed_file["new_file_path"] == "auth.py"
    assert "+def authenticate_user(username):" in changed_file["diff"]


def test_respects_max_commits(git_repo):
    path, _, _ = git_repo

    history = extract_commit_history(str(path), max_commits=1)

    assert len(history) == 1


def test_rejects_zero_max_commits(git_repo):
    path, _, _ = git_repo

    with pytest.raises(ValueError, match="at least 1"):
        extract_commit_history(str(path), max_commits=0)


def test_rejects_nonexistent_directory(tmp_path):
    missing_path = tmp_path / "does-not-exist"

    with pytest.raises(ValueError, match="path does not exist"):
        extract_commit_history(str(missing_path))


def test_rejects_non_git_directory(tmp_path):
    with pytest.raises(ValueError, match="not a Git repository"):
        extract_commit_history(str(tmp_path))
