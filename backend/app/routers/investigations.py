import logging

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.permissions import get_current_user
from app.reposentry_models import Investigation, Repository

from app.services.investigation_service import (
    create_investigation as run_investigation,
)


router = APIRouter(
    prefix="/investigations",
    tags=["Investigations"],
)


class InvestigationCreate(BaseModel):
    repository_id: int = Field(gt=0)
    question: str = Field(min_length=5, max_length=5000)


class InvestigationResponse(BaseModel):
    id: int
    repository_id: int
    requested_by: int
    question: str
    status: str
    answer: str | None
    citations: list[dict] | None = None

    # LangGraph execution details
    evidence_count: int | None = None
    execution_trace: list[str] | None = None
    verification_result: dict | None = None
    claim_verification_result: dict | None = None

    model_config = ConfigDict(from_attributes=True)
    
class InvestigationStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(running|completed|failed)$"
    )
    answer: str | None = Field(default=None, max_length=20000)



@router.post(
    "",
    response_model=InvestigationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_investigation(
    payload: InvestigationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        result = run_investigation(
            db=db,
            repository_id=payload.repository_id,
            user_id=current_user.id,
            question=payload.question,
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Investigation execution failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Investigation failed. Please try again.",
        ) from exc



@router.get("", response_model=list[InvestigationResponse])
def list_investigations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Investigation)
        .join(
            Repository,
            Investigation.repository_id == Repository.id,
        )
        .filter(
            Repository.owner_id == current_user.id,
            Investigation.requested_by == current_user.id,
        )
        .order_by(Investigation.created_at.desc())
        .all()
    )


@router.get("/{investigation_id}", response_model=InvestigationResponse)
def get_investigation(
    investigation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    investigation = (
        db.query(Investigation)
        .join(
            Repository,
            Investigation.repository_id == Repository.id,
        )
        .filter(
            Investigation.id == investigation_id,
            Repository.owner_id == current_user.id,
            Investigation.requested_by == current_user.id,
        )
        .first()
    )

    if investigation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investigation not found",
        )

    return investigation

@router.patch(
    "/{investigation_id}/status",
    response_model=InvestigationResponse,
)
def update_investigation_status(
    investigation_id: int,
    payload: InvestigationStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    investigation = (
        db.query(Investigation)
        .join(
            Repository,
            Investigation.repository_id == Repository.id,
        )
        .filter(
            Investigation.id == investigation_id,
            Repository.owner_id == current_user.id,
            Investigation.requested_by == current_user.id,
        )
        .first()
    )

    if investigation is None:
        raise HTTPException(
            status_code=404,
            detail="Investigation not found",
        )

    allowed_transitions = {
        "pending": {"running"},
        "running": {"completed", "failed"},
    }

    allowed_next = allowed_transitions.get(
        investigation.status, set()
    )

    if payload.status not in allowed_next:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot change status from "
                f"{investigation.status} to {payload.status}"
            ),
        )

    if payload.status == "completed" and not payload.answer:
        raise HTTPException(
            status_code=422,
            detail="An answer is required to complete an investigation",
        )

    investigation.status = payload.status

    if payload.answer is not None:
        investigation.answer = payload.answer

    db.commit()
    db.refresh(investigation)

    return investigation

@router.delete(
    "/{investigation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_investigation(
    investigation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    investigation = (
        db.query(Investigation)
        .join(
            Repository,
            Investigation.repository_id == Repository.id,
        )
        .filter(
            Investigation.id == investigation_id,
            Repository.owner_id == current_user.id,
            Investigation.requested_by == current_user.id,
        )
        .first()
    )

    if investigation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investigation not found",
        )

    db.delete(investigation)
    db.commit()
    return None