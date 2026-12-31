
from app.agents.investigation_state import InvestigationState
from app.services.claim_verification_service import (
    verify_report_claims,
)


def claim_verification_agent(state: InvestigationState) -> dict:
    """Verify report claims against retrieved evidence."""

    question = state.get("question", "")
    answer = state.get("answer", "")
    evidence = state.get("combined_evidence", [])

    result = verify_report_claims(
        question=question,
        answer=answer,
        evidence=evidence,
    )

    return {
        "original_answer": answer,
        "verified_answer": answer,
        "claim_verification_result": result,
        "execution_trace": state.get("execution_trace", [])
        + ["claim_verification_agent"],
    }
