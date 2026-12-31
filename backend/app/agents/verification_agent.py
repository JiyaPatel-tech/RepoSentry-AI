from app.agents.investigation_state import InvestigationState


def verification_agent(state: InvestigationState) -> dict:
    """Validate code, Git and dependency evidence."""

    evidence = state.get("combined_evidence", [])

    verified_evidence = []
    rejected_evidence = []
    issues = []

    for index, item in enumerate(evidence, start=1):
        evidence_type = item.get("evidence_type")

        if evidence_type == "code_chunk":
            is_valid = bool(
                item.get("content")
                and item.get("file_path")
                and item.get("start_line") is not None
            )

        elif evidence_type == "git_commit":
            is_valid = bool(
                item.get("commit_hash")
                and item.get("commit_message")
            )

        elif evidence_type == "dependency_finding":
            is_valid = bool(
                item.get("osv_id")
                and item.get("package")
                and item.get("installed_version")
                and item.get("file_path")
            )

        else:
            is_valid = False

        if is_valid:
            verified_evidence.append(item)
        else:
            rejected_evidence.append(item)
            issues.append(
                f"Evidence item {index} failed validation."
            )

    requires_retrieval = len(verified_evidence) == 0

    result = {
        "status": (
            "passed" if not requires_retrieval
            else "insufficient_evidence"
        ),
        "total_evidence": len(evidence),
        "verified_count": len(verified_evidence),
        "rejected_count": len(rejected_evidence),
        "issues": issues,
    }

    return {
        "combined_evidence": verified_evidence,
        "verification_result": result,
        "requires_retrieval": requires_retrieval,
        "execution_trace": state.get("execution_trace", [])
        + ["verification_agent"],
    }