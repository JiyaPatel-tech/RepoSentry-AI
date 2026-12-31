
from app.agents.investigation_state import InvestigationState


def planning_agent(state: InvestigationState) -> dict:
    """Plan investigation and select relevant evidence sources."""

    question = state.get("question", "").lower()

    dependency_keywords = dependency_keywords = [
        "dependency", "dependencies", "package",
        "library", "version", "cve", "osv",
        "ghsa", "advisory", "advisories",
        "vulnerability", "vulnerabilities",
        "finding", "findings", "supply chain",
        "lockfile", "uv.lock", "requirements", "pyproject",
    ]

    git_keywords = [
        "commit", "history", "change", "diff",
        "regression", "introduced",
    ]

    code_keywords = [
        "bug", "error", "code", "function",
        "source code", "implementation", "endpoint",
        "request handling", "root cause",
    ]

    run_dependencies = any(
        word in question for word in dependency_keywords
    )

    run_git = any(
        word in question for word in git_keywords
    )

    run_code = any(
        word in question for word in code_keywords
    )

    # Generic security investigations use code retrieval,
    # unless the question explicitly focuses on dependencies.
    if not run_dependencies and any(
        word in question for word in ["security", "vulnerability", "analyze"]
    ):
        run_code = True

    # Default to code retrieval if no source was selected.
    if not (run_code or run_git or run_dependencies):
        run_code = True

    plan = []

    if run_code:
        plan.append("Retrieve relevant source-code evidence.")

    if run_git:
        plan.append("Analyze Git commits, history and diffs.")

    if run_dependencies:
        plan.append("Analyze dependencies and security advisories.")

    plan.extend([
        "Verify findings against retrieved evidence.",
        "Generate an evidence-grounded report with citations.",
    ])

    return {
        "investigation_plan": plan,
        "run_code_analysis": run_code,
        "run_git_analysis": run_git,
        "run_dependency_analysis": run_dependencies,
        "execution_trace": ["planning_agent"],
    }
