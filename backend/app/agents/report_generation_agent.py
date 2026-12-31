from app.agents.investigation_state import InvestigationState
from app.services.llm_service import generate_investigation_analysis


def report_generation_agent(state: InvestigationState) -> dict:
    """Generate an evidence-grounded investigation report."""

    question = state.get("question", "")
    evidence = state.get("combined_evidence", [])
    verification = state.get("verification_result", {})

    if verification.get("status") != "passed":
        return {
            "answer": (
                "Report generation skipped because evidence "
                "verification did not pass."
            ),
            "execution_trace": state.get("execution_trace", [])
            + ["report_generation_agent"],
        }

    if not evidence:
        return {
            "answer": (
                "Insufficient evidence to generate an investigation report."
            ),
            "execution_trace": state.get("execution_trace", [])
            + ["report_generation_agent"],
        }

    answer = generate_investigation_analysis(
        question=question,
        evidence=evidence,
    )

    return {
        "answer": answer,
        "execution_trace": state.get("execution_trace", [])
        + ["report_generation_agent"],
    }