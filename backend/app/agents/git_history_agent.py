from sqlalchemy.orm import Session

from app.agents.investigation_state import InvestigationState
from app.services.git_evidence_retriever import retrieve_git_evidence


def create_git_history_agent(db: Session):
    """Create a Git history analysis node."""

    def git_history_agent(state: InvestigationState) -> dict:
        repository_id = state.get("repository_id")
        question = state.get("question", "")

        if not repository_id:
            return {
                "git_evidence": [],
                "errors": state.get("errors", [])
                + ["Git analysis skipped: repository_id is missing."],
                "execution_trace": state.get("execution_trace", [])
                + ["git_history_agent"],
            }

        evidence = retrieve_git_evidence(
            db=db,
            query_text=question,
            repository_id=repository_id,
            top_k=10,
        )

        return {
            "git_evidence": evidence,
            "execution_trace": state.get("execution_trace", [])
            + ["git_history_agent"],
        }

    return git_history_agent