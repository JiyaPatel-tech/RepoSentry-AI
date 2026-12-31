
from sqlalchemy.orm import Session

from app.reposentry_models import (
    Repository,
    GitCommit,
    GitCommitFile,
)
from app.services.git_history_service import extract_commit_history


def save_git_history(
    db: Session,
    repository_id: int,
    repository_path: str,
    max_commits: int = 50,
) -> dict:
    """
    Extract Git history and persist commits and changed files
    for an existing repository.
    """

    # Verify that the repository exists in our database.
    repository = db.get(Repository, repository_id)

    if repository is None:
        raise ValueError(
            f"Repository {repository_id} not found."
        )

    # Extract commit history from the local Git repository.
    commits = extract_commit_history(
        repository_path,
        max_commits=max_commits,
    )

    commits_inserted = 0
    commits_updated = 0
    files_saved = 0

    try:
        for commit_data in commits:

            # Check whether this commit is already stored.
            existing_commit = (
                db.query(GitCommit)
                .filter(
                    GitCommit.repository_id == repository_id,
                    GitCommit.commit_hash
                    == commit_data["commit_hash"],
                )
                .first()
            )

            if existing_commit is None:
                git_commit = GitCommit(
                    repository_id=repository_id,
                    commit_hash=commit_data["commit_hash"],
                    short_hash=commit_data["short_hash"],
                    author_name=commit_data["author_name"],
                    author_email=commit_data["author_email"],
                    message=commit_data["message"],
                    committed_at=commit_data["committed_at"],
                )

                db.add(git_commit)
                commits_inserted += 1

            else:
                # Refresh metadata if the commit already exists.
                git_commit = existing_commit

                git_commit.short_hash = commit_data["short_hash"]
                git_commit.author_name = commit_data["author_name"]
                git_commit.author_email = commit_data["author_email"]
                git_commit.message = commit_data["message"]
                git_commit.committed_at = commit_data["committed_at"]

                # Replace previously stored file changes.
                (
                    db.query(GitCommitFile)
                    .filter(
                        GitCommitFile.commit_id == git_commit.id
                    )
                    .delete(synchronize_session=False)
                )

                commits_updated += 1

            # Ensure the commit has a database ID.
            db.flush()

            # Save individual file changes.
            for file_data in commit_data["changed_files"]:
                file_path = (
                    file_data.get("file_path")
                    or file_data.get("new_file_path")
                    or file_data.get("old_file_path")
                    or "[unknown]"
                )

                git_file = GitCommitFile(
                    commit_id=git_commit.id,
                    file_path=file_path,
                    old_file_path=file_data.get("old_file_path"),
                    new_file_path=file_data.get("new_file_path"),
                    change_type=file_data["change_type"],
                    diff=file_data.get("diff", ""),
                )

                db.add(git_file)
                files_saved += 1

        # Save all changes in one transaction.
        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "repository_id": repository_id,
        "commits_processed": len(commits),
        "commits_inserted": commits_inserted,
        "commits_updated": commits_updated,
        "files_saved": files_saved,
    }
