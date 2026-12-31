
from datetime import datetime, timezone
from pathlib import Path

from git import (
    Repo,
    InvalidGitRepositoryError,
    NoSuchPathError,
    NULL_TREE,
)


def extract_commit_history(
    repository_path: str,
    max_commits: int = 50,
) -> list[dict]:

    if max_commits < 1:
        raise ValueError("max_commits must be at least 1.")

    path = Path(repository_path).resolve()

    if not path.exists() or not path.is_dir():
        raise ValueError("Repository path does not exist.")

    try:
        repo = Repo(path, search_parent_directories=False)
    except (InvalidGitRepositoryError, NoSuchPathError) as exc:
        raise ValueError("The provided path is not a Git repository.") from exc

    if repo.bare:
        raise ValueError("Bare repositories are not supported.")

    commits = []

    for commit in repo.iter_commits(max_count=max_commits):

        parents = commit.parents

        if parents:
            diffs = parents[0].diff(commit, create_patch=True)
        
        else:
            diffs = commit.diff(
                NULL_TREE,
                create_patch=True,
    )

        changed_files = []

        for diff in diffs:
            try:
                patch = diff.diff.decode("utf-8", errors="replace")
            except (AttributeError, UnicodeError):
                patch = ""

            changed_files.append({
                "file_path": diff.b_path or diff.a_path,
                "old_file_path": diff.a_path,
                "new_file_path": diff.b_path,
                "change_type": (
                    "added" if diff.new_file else
                    "deleted" if diff.deleted_file else
                    "renamed" if diff.renamed_file else
                    "modified"
                ),
                "diff": patch,
            })

        commits.append({
            "commit_hash": commit.hexsha,
            "short_hash": commit.hexsha[:12],
            "author_name": commit.author.name,
            "author_email": commit.author.email,
            "message": commit.message.strip(),
            "committed_at": datetime.fromtimestamp(
                commit.committed_date,
                tz=timezone.utc,
            ),
            "changed_files": changed_files,
        })

    return commits
