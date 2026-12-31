
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services import claim_verification_service as service


def mock_gemini(monkeypatch, claims):
    client = MagicMock()
    client.interactions.create.return_value = SimpleNamespace(
        output_text=__import__("json").dumps({"claims": claims})
    )
    monkeypatch.setattr(
        service, "get_gemini_client", lambda: client
    )
    return client


def sample_evidence():
    return [{
        "citation_id": "E1",
        "evidence_type": "code_chunk",
        "file_path": "app/auth.py",
        "start_line": 10,
        "end_line": 20,
        "content": "def authenticate(user): return user.is_active",
    }]


def test_empty_report_returns_inconclusive():
    result = service.verify_report_claims(
        question="Check authentication",
        answer="",
        evidence=sample_evidence(),
    )

    assert result["status"] == "inconclusive"
    assert result["total_claims"] == 0


def test_missing_evidence_returns_inconclusive():
    result = service.verify_report_claims(
        question="Check authentication",
        answer="Authentication works.",
        evidence=[],
    )

    assert result["status"] == "inconclusive"
    assert "No citation-linked evidence was available." in result["issues"]


def test_supported_claim_passes(monkeypatch):
    mock_gemini(monkeypatch, [{
        "claim": "Authentication checks user activity.",
        "citation_ids": ["E1"],
        "verdict": "supported",
        "reason": "The supplied code checks is_active.",
    }])

    result = service.verify_report_claims(
        question="Check authentication",
        answer="Authentication checks user activity [E1].",
        evidence=sample_evidence(),
    )

    assert result["status"] == "passed"
    assert result["supported_count"] == 1
    assert result["unsupported_count"] == 0


def test_unsupported_claim_requires_review(monkeypatch):
    mock_gemini(monkeypatch, [{
        "claim": "Authentication uses encryption.",
        "citation_ids": ["E1"],
        "verdict": "unsupported",
        "reason": "The evidence does not show encryption.",
    }])

    result = service.verify_report_claims(
        question="Check authentication",
        answer="Authentication uses encryption [E1].",
        evidence=sample_evidence(),
    )

    assert result["status"] == "review_required"
    assert result["unsupported_count"] == 1


def test_unknown_citation_becomes_uncertain(monkeypatch):
    mock_gemini(monkeypatch, [{
        "claim": "The application uses encryption.",
        "citation_ids": ["E99"],
        "verdict": "supported",
        "reason": "Claim assessed by model.",
    }])

    result = service.verify_report_claims(
        question="Check authentication",
        answer="The application uses encryption [E99].",
        evidence=sample_evidence(),
    )

    assert result["status"] == "review_required"
    assert result["uncertain_count"] == 1
    assert result["claims"][0]["verdict"] == "uncertain"


def test_uncited_supported_claim_becomes_unsupported(monkeypatch):
    mock_gemini(monkeypatch, [{
        "claim": "The application is secure.",
        "citation_ids": [],
        "verdict": "supported",
        "reason": "No citation provided.",
    }])

    result = service.verify_report_claims(
        question="Check security",
        answer="The application is secure.",
        evidence=sample_evidence(),
    )

    assert result["status"] == "review_required"
    assert result["unsupported_count"] == 1


def test_evidence_scope_claim_passes_when_type_is_absent(monkeypatch):
    mock_gemini(monkeypatch, [{
        "claim": "No source-code evidence was retrieved.",
        "claim_type": "evidence_scope",
        "scope_evidence_type": "code_chunk",
        "scope_condition": "none_present",
        "citation_ids": [],
        "verdict": "unsupported",
        "reason": "Model assessment.",
    }])

    evidence = [{
        "citation_id": "E1",
        "evidence_type": "git_commit",
        "file_path": "HISTORY.md",
        "content": "A release history change.",
    }]

    result = service.verify_report_claims(
        question="Analyze authentication",
        answer="No source-code evidence was retrieved.",
        evidence=evidence,
    )

    assert result["status"] == "passed"
    assert result["supported_count"] == 1
    assert result["claims"][0]["verdict"] == "supported"
    assert "not found" in result["claims"][0]["reason"]


def test_evidence_scope_claim_fails_when_type_is_present(monkeypatch):
    mock_gemini(monkeypatch, [{
        "claim": "No source-code evidence was retrieved.",
        "claim_type": "evidence_scope",
        "scope_evidence_type": "code_chunk",
        "scope_condition": "none_present",
        "citation_ids": [],
        "verdict": "supported",
        "reason": "Model assessment.",
    }])

    result = service.verify_report_claims(
        question="Analyze authentication",
        answer="No source-code evidence was retrieved.",
        evidence=sample_evidence(),
    )

    assert result["status"] == "review_required"
    assert result["unsupported_count"] == 1
    assert result["claims"][0]["verdict"] == "unsupported"
