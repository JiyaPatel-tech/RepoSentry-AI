
from sqlalchemy.orm import Session

from app.reposentry_models import FunctionCall


def get_function_callers(
    db: Session,
    repository_id: int,
    function_name: str,
) -> list[FunctionCall]:
    """
    Retrieve all functions that call the specified function
    within a particular repository.
    """
    return (
        db.query(FunctionCall)
        .filter(
            FunctionCall.repository_id == repository_id,
            FunctionCall.callee_name == function_name,
        )
        .order_by(FunctionCall.file_path, FunctionCall.line_number)
        .all()
    )


def get_function_callees(
    db: Session,
    repository_id: int,
    function_name: str,
) -> list[FunctionCall]:
    """
    Retrieve all functions called by the specified function
    within a particular repository.
    """
    return (
        db.query(FunctionCall)
        .filter(
            FunctionCall.repository_id == repository_id,
            FunctionCall.caller_name == function_name,
        )
        .order_by(FunctionCall.file_path, FunctionCall.line_number)
        .all()
    )
