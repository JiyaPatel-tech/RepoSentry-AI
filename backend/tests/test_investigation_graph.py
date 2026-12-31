
from app.agents import investigation_graph as graph_module


def test_graph_executes_claim_verification_after_report(monkeypatch):
    trace = []

    def fake_planning(state):
        trace.append("planning")
        return {
            "run_code_analysis": False,
            "run_git_analysis": False,
            "run_dependency_analysis": False,
            "execution_trace": ["planning_agent"],
        }

    def fake_verification(state):
        trace.append("verification")
        return {
            "verification_result": {"status": "passed"},
            "execution_trace": state.get("execution_trace", [])
            + ["verification_agent"],
        }

    def fake_report(state):
        trace.append("report_generation")
        return {
            "answer": "Authentication checks user activity.",
            "execution_trace": state.get("execution_trace", [])
            + ["report_generation_agent"],
        }

    def fake_claim_verification(state):
        trace.append("claim_verification")
        return {
            "claim_verification_result": {
                "status": "passed",
                "total_claims": 1,
                "supported_count": 1,
                "unsupported_count": 0,
                "uncertain_count": 0,
                "claims": [],
                "issues": [],
            },
            "execution_trace": state.get("execution_trace", [])
            + ["claim_verification_agent"],
        }

    monkeypatch.setattr(
        graph_module, "planning_agent", fake_planning
    )
    monkeypatch.setattr(
        graph_module, "verification_agent", fake_verification
    )
    monkeypatch.setattr(
        graph_module, "report_generation_agent", fake_report
    )
    monkeypatch.setattr(
        graph_module, "claim_verification_agent",
        fake_claim_verification,
    )

    monkeypatch.setattr(
        graph_module,
        "create_code_retrieval_agent",
        lambda db: lambda state: {},
    )
    monkeypatch.setattr(
        graph_module,
        "create_git_history_agent",
        lambda db: lambda state: {},
    )
    monkeypatch.setattr(
        graph_module,
        "create_dependency_security_agent",
        lambda db: lambda state: {},
    )

    graph = graph_module.create_investigation_graph(db=None)

    result = graph.invoke({
        "question": "Why does authentication fail?",
        "execution_trace": [],
        "code_evidence": [],
        "git_evidence": [],
        "dependency_evidence": [],
    })

    assert trace == [
        "planning",
        "verification",
        "report_generation",
        "claim_verification",
    ]

    assert result["claim_verification_result"]["status"] == "passed"

    assert result["execution_trace"][-1] == "claim_verification_agent"
