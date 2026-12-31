import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.permissions import get_current_user
from app.reposentry_models import Repository
from app.schemas import RepositoryCreate, RepositoryResponse
from app.services.dependency_ingestion_service import (
    parse_dependency_manifests,
)
from app.services.dependency_persistence_service import (
    save_repository_dependencies,
)
from app.services.git_persistence_service import save_git_history
from app.services.osv_scan_service import scan_repository_dependencies
from app.services.repository_code_indexer import index_repository_code
from app.services.repository_ingestion_service import (
    STORAGE_ROOT,
    clone_repository,
    sync_repository,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/repositories", tags=["Repositories"])


@router.post(
    "",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_repository(
    repository_data: RepositoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = Repository(
        name=repository_data.name.strip(),
        provider=repository_data.provider,
        remote_url=repository_data.remote_url,
        default_branch=repository_data.default_branch.strip(),
        description=repository_data.description,
        status="pending",
        owner_id=current_user.id,
    )

    db.add(repository)
    db.commit()
    db.refresh(repository)

    return repository


@router.get("", response_model=list[RepositoryResponse])
def list_repositories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Repository)
        .where(Repository.owner_id == current_user.id)
        .order_by(Repository.created_at.desc())
    )

    return db.scalars(statement).all()


@router.get("/{repository_id}", response_model=RepositoryResponse)
def get_repository(
    repository_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = db.scalar(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.owner_id == current_user.id,
        )
    )

    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    return repository


@router.post("/{repository_id}/ingest")
def ingest_repository(
    repository_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = db.scalar(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.owner_id == current_user.id,
        )
    )

    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    if not repository.remote_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository does not have a remote URL.",
        )

    if repository.provider not in ("github", "gitlab"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only GitHub and GitLab remote repositories are supported.",
        )

    repository.status = "ingesting"
    db.commit()

    try:
        repository_path = clone_repository(
            repository_id=repository.id,
            repository_url=repository.remote_url,
            provider=repository.provider,
        )

        result = save_git_history(
            db=db,
            repository_id=repository.id,
            repository_path=repository_path,
        )

        code_index_result = index_repository_code(
            db=db,
            repository_id=repository.id,
            repository_path=repository_path,
        )

        repository.status = "ready"
        db.commit()

        return {
            "message": "Repository ingested successfully.",
            "repository_id": repository.id,
            "status": repository.status,
            **result,
            "code_indexing": code_index_result,
        }

    except ValueError as exc:
        db.rollback()

        repository = db.get(Repository, repository_id)
        if repository is not None:
            repository.status = "failed"
            db.commit()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Repository ingestion failed for repo_id=%s", repository_id)
        db.rollback()

        repository = db.get(Repository, repository_id)
        if repository is not None:
            repository.status = "failed"
            db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Repository ingestion failed.",
        ) from exc


@router.post("/{repository_id}/sync")
def synchronize_repository(
    repository_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = db.scalar(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.owner_id == current_user.id,
        )
    )

    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    if not repository.remote_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository does not have a remote URL.",
        )

    if repository.provider not in ("github", "gitlab"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only GitHub and GitLab remote repositories are supported.",
        )

    repository.status = "syncing"
    db.commit()

    try:
        repository_path = sync_repository(
            repository_id=repository.id,
            repository_url=repository.remote_url,
            provider=repository.provider,
            default_branch=repository.default_branch,
        )

        result = save_git_history(
            db=db,
            repository_id=repository.id,
            repository_path=repository_path,
        )

        code_index_result = index_repository_code(
            db=db,
            repository_id=repository.id,
            repository_path=repository_path,
        )

        repository.status = "ready"
        db.commit()

        return {
            "message": "Repository synchronized successfully.",
            "repository_id": repository.id,
            "status": repository.status,
            **result,
            "code_indexing": code_index_result,
        }

    except ValueError as exc:
        db.rollback()
        repository = db.get(Repository, repository_id)

        if repository is not None:
            repository.status = "failed"
            db.commit()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Repository synchronization failed for repo_id=%s", repository_id)
        db.rollback()
        repository = db.get(Repository, repository_id)

        if repository is not None:
            repository.status = "failed"
            db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Repository synchronization failed.",
        ) from exc


@router.post("/{repository_id}/dependencies/ingest")
def ingest_repository_dependencies(
    repository_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = db.scalar(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.owner_id == current_user.id,
        )
    )

    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    repository_path = (STORAGE_ROOT / str(repository_id)).resolve()

    if (
        repository_path.parent != STORAGE_ROOT.resolve()
        or not repository_path.is_dir()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository has not been cloned. Ingest the repository first.",
        )

    try:
        dependencies = parse_dependency_manifests(str(repository_path))

        result = save_repository_dependencies(
            db=db,
            repository_id=repository_id,
            dependencies=dependencies,
        )

        db.commit()

        return {
            "message": "Dependency ingestion completed.",
            "repository_id": repository_id,
            **result,
        }

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Dependency ingestion failed for repo_id=%s", repository_id)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Dependency ingestion failed.",
        ) from exc


@router.post("/{repository_id}/dependencies/scan")
def scan_repository_vulnerabilities(
    repository_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = db.scalar(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.owner_id == current_user.id,
        )
    )

    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    try:
        result = scan_repository_dependencies(
            db=db,
            repository_id=repository_id,
        )

        return {
            "message": "Dependency vulnerability scan completed.",
            "repository_id": repository_id,
            **result,
        }

    except Exception as exc:
        logger.exception("Dependency vulnerability scan failed for repo_id=%s", repository_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Dependency vulnerability scan failed.",
        ) from exc

@router.delete("/{repository_id}", status_code=status.HTTP_200_OK)
def delete_repository(
    repository_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repository = (
        db.query(Repository)
        .filter(Repository.id == repository_id)
        .first()
    )

    if not repository:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    if repository.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this repository.",
        )

    repo_name = repository.name
    db.delete(repository)
    db.commit()

    # Also remove the cloned folder from disk
    repo_path = (STORAGE_ROOT / str(repository_id)).resolve()
    if repo_path.parent == STORAGE_ROOT.resolve() and repo_path.is_dir():
        shutil.rmtree(repo_path, ignore_errors=True)

    return {"message": f"Repository '{repo_name}' deleted."}