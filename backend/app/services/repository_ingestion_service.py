
import re
from pathlib import Path
from urllib.parse import urlparse

from git import Repo, GitCommandError, InvalidGitRepositoryError


# Repository storage inside the backend directory.
STORAGE_ROOT = Path(__file__).resolve().parents[2] / "data" / "repositories"

# Only explicitly supported public Git hosting providers.
ALLOWED_HOSTS = {
    "github": {"github.com"},
    "gitlab": {"gitlab.com"},
}


def validate_repository_url(url: str, provider: str) -> str:
    """Validate a public HTTPS Git repository URL."""

    if provider not in ALLOWED_HOSTS:
        raise ValueError("Unsupported repository provider.")

    if not url or len(url) > 500:
        raise ValueError("Invalid repository URL.")

    parsed = urlparse(url)

    if parsed.scheme != "https":
        raise ValueError("Only HTTPS repository URLs are supported.")

    if parsed.hostname not in ALLOWED_HOSTS[provider]:
        raise ValueError("Repository host is not allowed.")

    if parsed.username or parsed.password:
        raise ValueError("Credentials must not be included in repository URLs.")

    if parsed.query or parsed.fragment:
        raise ValueError("Repository URL must not contain query parameters or fragments.")

    if not re.fullmatch(
    r"/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+/?(?:\.git)?",
    parsed.path,
):
        raise ValueError("Invalid repository URL path.")

    return url.rstrip("/")


def clone_repository(
    repository_id: int,
    repository_url: str,
    provider: str,
) -> str:
    """
    Clone a remote repository into controlled local storage.

    Existing clones are preserved and are never overwritten.
    """

    if repository_id < 1:
        raise ValueError("Repository ID must be positive.")

    validated_url = validate_repository_url(repository_url, provider)

    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)

    destination = (STORAGE_ROOT / str(repository_id)).resolve()

    if destination.parent != STORAGE_ROOT.resolve():
        raise ValueError("Invalid repository storage path.")

    if destination.exists():
        raise ValueError(
            "Repository has already been cloned. "
            "Use repository synchronization instead."
        )

    try:
        Repo.clone_from(
            validated_url,
            str(destination),
            env={"GIT_TERMINAL_PROMPT": "0"},
        )

    except (GitCommandError, InvalidGitRepositoryError, OSError) as exc:
        # Remove incomplete clones after a failed operation.
        if destination.exists():
            import shutil
            shutil.rmtree(destination, ignore_errors=True)

        raise ValueError(
            "Repository cloning failed. Check the URL and repository access."
        ) from exc

    return str(destination)

def sync_repository(
    repository_id: int,
    repository_url: str,
    provider: str,
    default_branch: str,
) -> str:
    """
    Fetch and fast-forward an existing repository clone.
    Never overwrites local changes or performs a forced update.
    """

    if repository_id < 1:
        raise ValueError("Repository ID must be positive.")

    validated_url = validate_repository_url(repository_url, provider)

    if not default_branch or not re.fullmatch(
        r"[A-Za-z0-9._/-]+",
        default_branch,
    ):
        raise ValueError("Invalid default branch.")

    destination = (STORAGE_ROOT / str(repository_id)).resolve()

    if destination.parent != STORAGE_ROOT.resolve():
        raise ValueError("Invalid repository storage path.")

    if not destination.exists():
        raise ValueError("Repository has not been cloned yet.")

    try:
        repo = Repo(str(destination), search_parent_directories=False)

        if repo.bare:
            raise ValueError("Invalid Git repository.")

        origin = repo.remote("origin")

        if origin.url.rstrip("/") != validated_url:
            raise ValueError("Repository remote URL does not match.")

        origin.fetch(env={"GIT_TERMINAL_PROMPT": "0"})

        remote_branch = f"origin/{default_branch}"

        if remote_branch not in [
            ref.name for ref in repo.references
        ]:
            raise ValueError("Default branch was not found on remote.")

        if repo.head.is_detached:
            repo.git.checkout(default_branch)
        elif repo.active_branch.name != default_branch:
            if default_branch in repo.heads:
                repo.git.checkout(default_branch)
            else:
                repo.git.checkout(
                    "-b",
                    default_branch,
                    remote_branch,
                )

        repo.git.merge("--ff-only", remote_branch)

        return str(destination)

    except ValueError:
        raise

    except (
        GitCommandError,
        InvalidGitRepositoryError,
        OSError,
    ) as exc:
        raise ValueError(
            "Repository synchronization failed. "
            "Check the remote repository and local changes."
        ) from exc