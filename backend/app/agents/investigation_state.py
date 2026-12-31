from typing import Any, TypedDict


class InvestigationState(TypedDict, total=False):
    """Shared state passed between RepoSentry investigation agents."""

    # Investigation context
    investigation_id: int
    repository_id: int
    user_id: int
    question: str

    # Planning
    investigation_plan: list[str]
    run_code_analysis: bool
    run_git_analysis: bool
    run_dependency_analysis: bool

    # Retrieved evidence
    code_evidence: list[dict[str, Any]]
    git_evidence: list[dict[str, Any]]
    dependency_evidence: list[dict[str, Any]]
    combined_evidence: list[dict[str, Any]]

    # Evidence verification
    verification_result: dict[str, Any]
    requires_retrieval: bool

    # Report
    answer: str
    original_answer: str
    verified_answer: str
    citations: list[dict[str, Any]]

    # Claim-level verification
    claim_verification_result: dict[str, Any]

    # Workflow monitoring
    errors: list[str]
    execution_trace: list[str]
    