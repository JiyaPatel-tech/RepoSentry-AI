
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services import llm_service


def test_generates_report_using_code_and_git_evidence(monkeypatch):
    """Verify that both evidence types are included in Gemini's prompt."""

    mock_client = MagicMock()

    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="## Investigation Summary\nAuthentication changes identified."
    )

    monkeypatch.setattr(
        llm_service,
        "get_gemini_client",
        lambda: mock_client,
    )

    evidence = [
        {
            "evidence_type": "code_chunk",
            "chunk_id": 1,
            "file_path": "app/auth.py",
            "start_line": 10,
            "end_line": 20,
            "content": "def validate_token(token): return token is not None",
            "similarity": 0.92,
        },
        {
            "evidence_type": "git_commit",
            "commit_hash": "abcdef1234567890",
            "short_hash": "abcdef123456",
            "author_name": "Developer",
            "author_email": "developer@example.com",
            "committed_at": "2026-11-25T10:00:00+00:00",
            "commit_message": "Add token validation",
            "file_path": "app/auth.py",
            "old_file_path": "app/auth.py",
            "new_file_path": "app/auth.py",
            "change_type": "modified",
            "diff": "+def validate_token(token):",
        },
    ]

    result = llm_service.generate_investigation_analysis(
        question="What changed in token validation?",
        evidence=evidence,
    )

    assert "Authentication changes identified." in result

    mock_client.interactions.create.assert_called_once()

    call_arguments = mock_client.interactions.create.call_args.kwargs
    prompt = call_arguments["input"]

    assert "What changed in token validation?" in prompt
    assert "app/auth.py" in prompt
    assert "validate_token" in prompt
    assert "Add token validation" in prompt
    assert "abcdef123456" in prompt
    assert "RETRIEVED SOURCE-CODE EVIDENCE" in prompt
    assert "RETRIEVED GIT-HISTORY EVIDENCE" in prompt
    assert "historical changes" in prompt.lower()


def test_generates_report_with_only_code_evidence(monkeypatch):
    """Verify that the service works without Git-history evidence."""

    mock_client = MagicMock()

    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="Code analysis completed."
    )

    monkeypatch.setattr(
        llm_service,
        "get_gemini_client",
        lambda: mock_client,
    )

    evidence = [
        {
            "evidence_type": "code_chunk",
            "chunk_id": 2,
            "file_path": "app/database.py",
            "start_line": 5,
            "end_line": 12,
            "content": "def connect(): pass",
            "similarity": 0.88,
        }
    ]

    result = llm_service.generate_investigation_analysis(
        question="Explain the database connection.",
        evidence=evidence,
    )

    assert result == "Code analysis completed."

    prompt = mock_client.interactions.create.call_args.kwargs["input"]

    assert "app/database.py" in prompt
    assert "No Git-history evidence was retrieved." in prompt


def test_generates_report_with_only_git_evidence(monkeypatch):
    """Verify that Git history can be analyzed without code chunks."""

    mock_client = MagicMock()

    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="Git history analysis completed."
    )

    monkeypatch.setattr(
        llm_service,
        "get_gemini_client",
        lambda: mock_client,
    )

    evidence = [
        {
            "evidence_type": "git_commit",
            "commit_hash": "123456789abcdef",
            "short_hash": "123456789abc",
            "author_name": "Developer",
            "author_email": "developer@example.com",
            "committed_at": "2026-11-25T10:00:00+00:00",
            "commit_message": "Fix authentication check",
            "file_path": "app/auth.py",
            "old_file_path": "app/auth.py",
            "new_file_path": "app/auth.py",
            "change_type": "modified",
            "diff": "+if not token:",
        }
    ]

    result = llm_service.generate_investigation_analysis(
        question="What authentication fix was committed?",
        evidence=evidence,
    )

    assert result == "Git history analysis completed."

    prompt = mock_client.interactions.create.call_args.kwargs["input"]

    assert "Fix authentication check" in prompt
    assert "No source-code evidence was retrieved." in prompt


def test_empty_evidence_does_not_call_gemini(monkeypatch):
    """Verify that empty evidence is handled without an API call."""

    mock_client = MagicMock()

    monkeypatch.setattr(
        llm_service,
        "get_gemini_client",
        lambda: mock_client,
    )

    result = llm_service.generate_investigation_analysis(
        question="Investigate authentication.",
        evidence=[],
    )

    assert "Insufficient evidence" in result
    mock_client.interactions.create.assert_not_called()


def test_empty_question_is_rejected():
    """Verify that an empty investigation question is rejected."""

    with pytest.raises(ValueError, match="Investigation question"):
        llm_service.generate_investigation_analysis(
            question=" ",
            evidence=[],
        )


def test_empty_gemini_response_is_rejected(monkeypatch):
    """Verify that an empty Gemini response raises an error."""

    mock_client = MagicMock()

    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text=""
    )

    monkeypatch.setattr(
        llm_service,
        "get_gemini_client",
        lambda: mock_client,
    )

    with pytest.raises(RuntimeError, match="empty response"):
        llm_service.generate_investigation_analysis(
            question="Investigate authentication.",
            evidence=[
                {
                    "evidence_type": "code_chunk",
                    "file_path": "app/auth.py",
                    "content": "def authenticate(): pass",
                }
            ],
        )

def test_generates_report_with_dependency_security_evidence(monkeypatch):
    """Verify dependency findings are passed as a separate evidence type."""

    mock_client = MagicMock()
    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="Dependency security analysis completed."
    )

    monkeypatch.setattr(
        llm_service,
        "get_gemini_client",
        lambda: mock_client,
    )

    evidence = [
        {
            "evidence_type": "dependency_finding",
            "citation_id": "E1",
            "finding_id": 22,
            "osv_id": "GHSA-example",
            "package": "urllib3",
            "ecosystem": "PyPI",
            "installed_version": "1.25.8",
            "severity": "high",
            "title": "Example vulnerability",
            "description": "Example security advisory.",
            "file_path": "requirements.txt",
            "status": "open",
            "references": ["https://example.com/advisory"],
        }
    ]

    result = llm_service.generate_investigation_analysis(
        question="Analyze dependency vulnerabilities.",
        evidence=evidence,
    )

    assert result == "Dependency security analysis completed."

    prompt = mock_client.interactions.create.call_args.kwargs["input"]

    assert "RETRIEVED DEPENDENCY-SECURITY EVIDENCE" in prompt
    assert "GHSA-example" in prompt
    assert "urllib3" in prompt
    assert "1.25.8" in prompt
    assert "Citation ID: E1" in prompt
    assert "No source-code evidence was retrieved." in prompt
    assert "No Git-history evidence was retrieved." in prompt