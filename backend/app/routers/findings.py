import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, computed_field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.permissions import get_current_user
from app.reposentry_models import Repository, SecurityFinding


router = APIRouter(prefix="/findings", tags=["Security Findings"])


class FindingResponse(BaseModel):
    id: int
    repository_id: int
    title: str
    description: str
    severity: str
    category: str
    file_path: str
    start_line: int | None
    end_line: int | None
    evidence: str
    status: str

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def confidence_score(self) -> int | None:
        try:
            evidence_data = json.loads(self.evidence)
        except (TypeError, json.JSONDecodeError):
            return None

        if not isinstance(evidence_data, dict):
            return None

        score = evidence_data.get("confidence_score")

        if isinstance(score, int) and not isinstance(score, bool):
            return score

        return None


class FindingStatusUpdate(BaseModel):
    status: Literal["open", "in_review", "resolved", "false_positive"]


@router.get("", response_model=list[FindingResponse])
def list_findings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(SecurityFinding)
        .join(
            Repository,
            SecurityFinding.repository_id == Repository.id,
        )
        .filter(Repository.owner_id == current_user.id)
        .order_by(SecurityFinding.created_at.desc())
        .all()
    )


@router.get("/{finding_id}", response_model=FindingResponse)
def get_finding(
    finding_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    finding = (
        db.query(SecurityFinding)
        .join(
            Repository,
            SecurityFinding.repository_id == Repository.id,
        )
        .filter(
            SecurityFinding.id == finding_id,
            Repository.owner_id == current_user.id,
        )
        .first()
    )

    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")

    return finding


@router.patch("/{finding_id}/status", response_model=FindingResponse)
def update_finding_status(
    finding_id: int,
    payload: FindingStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    finding = (
        db.query(SecurityFinding)
        .join(
            Repository,
            SecurityFinding.repository_id == Repository.id,
        )
        .filter(
            SecurityFinding.id == finding_id,
            Repository.owner_id == current_user.id,
        )
        .first()
    )

    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found")

    finding.status = payload.status
    db.commit()
    db.refresh(finding)

    return finding
