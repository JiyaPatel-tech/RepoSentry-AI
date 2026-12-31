
from langgraph.graph import StateGraph, START, END

from app.agents.investigation_state import InvestigationState
from app.agents.planning_agent import planning_agent
from app.agents.code_retrieval_agent import create_code_retrieval_agent
from app.agents.git_history_agent import create_git_history_agent
from app.agents.dependency_security_agent import (
    create_dependency_security_agent,
)
from app.agents.verification_agent import verification_agent
from app.agents.report_generation_agent import report_generation_agent
from app.agents.claim_verification_agent import (
    claim_verification_agent,
)

def create_investigation_graph(db):
    """Build and compile the RepoSentry LangGraph workflow."""

    code_agent = create_code_retrieval_agent(db)
    git_agent = create_git_history_agent(db)
    dependency_agent = create_dependency_security_agent(db)

    def combine_evidence(state: InvestigationState) -> dict:
        """Combine evidence and assign citation IDs."""

        evidence = (
            state.get("code_evidence", [])
            + state.get("git_evidence", [])
            + state.get("dependency_evidence", [])
        )

        # The dependency agent returns individual findings.
        # Preserve only actual evidence records.
        evidence = [
            item for item in evidence
            if item.get("evidence_type") in (
                "code_chunk",
                "git_commit",
                "dependency_finding",
            )
        ]

        from app.services.investigation_service import build_citations

        citations = build_citations(evidence)

        for item, citation in zip(evidence, citations):
            item["citation_id"] = citation["citation_id"]

        return {
            "combined_evidence": evidence,
            "citations": citations,
            "execution_trace": state.get("execution_trace", [])
            + ["combine_evidence"],
        }

    def route_after_planning(state: InvestigationState):
        if state.get("run_code_analysis"):
            return "code_retrieval"

        if state.get("run_git_analysis"):
            return "git_history"

        if state.get("run_dependency_analysis"):
            return "dependency_security"

        return "combine_evidence"

    def route_after_code(state: InvestigationState):
        if state.get("run_git_analysis"):
            return "git_history"

        if state.get("run_dependency_analysis"):
            return "dependency_security"

        return "combine_evidence"

    def route_after_git(state: InvestigationState):
        if state.get("run_dependency_analysis"):
            return "dependency_security"

        return "combine_evidence"

    workflow = StateGraph(InvestigationState)

    workflow.add_node("planning", planning_agent)
    workflow.add_node("code_retrieval", code_agent)
    workflow.add_node("git_history", git_agent)
    workflow.add_node("dependency_security", dependency_agent)
    workflow.add_node("combine_evidence", combine_evidence)
    workflow.add_node("verification", verification_agent)
    workflow.add_node("report_generation", report_generation_agent)
    workflow.add_node(
    "claim_verification",
    claim_verification_agent,
)

    workflow.add_edge(START, "planning")

    workflow.add_conditional_edges(
        "planning",
        route_after_planning,
        {
            "code_retrieval": "code_retrieval",
            "git_history": "git_history",
            "dependency_security": "dependency_security",
            "combine_evidence": "combine_evidence",
        },
    )

    workflow.add_conditional_edges(
        "code_retrieval",
        route_after_code,
        {
            "git_history": "git_history",
            "dependency_security": "dependency_security",
            "combine_evidence": "combine_evidence",
        },
    )

    workflow.add_conditional_edges(
        "git_history",
        route_after_git,
        {
            "dependency_security": "dependency_security",
            "combine_evidence": "combine_evidence",
        },
    )

    workflow.add_edge("dependency_security", "combine_evidence")
    workflow.add_edge("combine_evidence", "verification")

    workflow.add_conditional_edges(
        "verification",
        lambda state: (
            "report_generation"
            if state.get("verification_result", {}).get("status") == "passed"
            else END
        ),
        {
            "report_generation": "report_generation",
            END: END,
        },
    )

    workflow.add_edge(
        "report_generation",
        "claim_verification",
    )
    workflow.add_edge("claim_verification", END)

    return workflow.compile()
