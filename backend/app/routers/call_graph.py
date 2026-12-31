
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.permissions import get_current_user
from app.reposentry_models import Repository
from app.services.call_graph_retrieval import (
    get_function_callers,
    get_function_callees,
)


router = APIRouter(
    prefix="/call-graph",
    tags=["Call Graph"],
)


class FunctionCallResponse(BaseModel):
    id: int
    repository_id: int
    file_path: str
    caller_name: str
    callee_name: str
    line_number: int
    index_version: str

    model_config = ConfigDict(from_attributes=True)


def verify_repository_access(
    db: Session,
    repository_id: int,
    current_user: User,
):
    repository = (
        db.query(Repository)
        .filter(
            Repository.id == repository_id,
            Repository.owner_id == current_user.id,
        )
        .first()
    )

    if repository is None:
        raise HTTPException(
            status_code=404,
            detail="Repository not found",
        )


@router.get(
    "/{repository_id}/callers",
    response_model=list[FunctionCallResponse],
)
def retrieve_function_callers(
    repository_id: int,
    function_name: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_repository_access(db, repository_id, current_user)

    return get_function_callers(
        db,
        repository_id,
        function_name,
    )


@router.get(
    "/{repository_id}/callees",
    response_model=list[FunctionCallResponse],
)
def retrieve_function_callees(
    repository_id: int,
    function_name: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_repository_access(db, repository_id, current_user)

    return get_function_callees(
        db,
        repository_id,
        function_name,
    )
