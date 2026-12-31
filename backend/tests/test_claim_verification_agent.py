
from app.agents import claim_verification_agent as agent


def test_claim_verification_agent_calls_service(monkeypatch):
    expected_result = {
        "status": "passed",
        "claims": [],
        "total_claims": 0,
        "supported_count": 0,
        "unsupported_count": 0,
        "uncertain_count": 0,
        "issues": [],
    }

    captured = {}

    def fake_verify_report_claims(question, answer, evidence):
        captured["question"] = question
        captured["answer"] = answer
        captured["evidence"] = evidence
        return expected_result

    monkeypatch.setattr(
        agent,
        "verify_report_claims",
        fake_verify_report_claims,
    )

    state = {
        "question": "Why does authentication fail?",
        "answer": "Authentication checks user activity.",
        "combined_evidence": [{"citation_id": "E1"}],
        "execution_trace": ["report_generation_agent"],
    }

    result = agent.claim_verification_agent(state)

    assert captured["question"] == state["question"]
    assert captured["answer"] == state["answer"]
    assert captured["evidence"] == state["combined_evidence"]

    assert result["claim_verification_result"] == expected_result
    assert result["original_answer"] == state["answer"]
    assert result["verified_answer"] == state["answer"]
    assert result["execution_trace"] == [
        "report_generation_agent",
        "claim_verification_agent",
    ]
