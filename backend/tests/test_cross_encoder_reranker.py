
from unittest.mock import MagicMock, patch

import pytest

from app.services.cross_encoder_reranker import rerank_evidence


def test_rerank_evidence_sorts_by_score():
    evidence = [
        {
            "evidence_type": "code_chunk",
            "file_path": "database.py",
            "content": "def connect_database(): pass",
        },
        {
            "evidence_type": "code_chunk",
            "file_path": "auth.py",
            "content": "def authenticate_user(token): pass",
        },
    ]

    mock_model = MagicMock()
    mock_model.predict.return_value = [0.2, 0.9]

    with patch(
        "app.services.cross_encoder_reranker.get_reranker",
        return_value=mock_model,
    ):
        results = rerank_evidence(
            query_text="authenticate user",
            evidence=evidence,
            top_k=2,
        )

    assert len(results) == 2
    assert results[0]["file_path"] == "auth.py"
    assert results[1]["file_path"] == "database.py"
    assert results[0]["rerank_score"] == pytest.approx(0.9)
    assert results[0]["ranking_method"] == "cross_encoder"


def test_rerank_evidence_respects_top_k():
    evidence = [
        {"file_path": "a.py", "content": "first"},
        {"file_path": "b.py", "content": "second"},
        {"file_path": "c.py", "content": "third"},
    ]

    mock_model = MagicMock()
    mock_model.predict.return_value = [0.3, 0.9, 0.6]

    with patch(
        "app.services.cross_encoder_reranker.get_reranker",
        return_value=mock_model,
    ):
        results = rerank_evidence(
            query_text="test query",
            evidence=evidence,
            top_k=2,
        )

    assert len(results) == 2
    assert results[0]["file_path"] == "b.py"
    assert results[1]["file_path"] == "c.py"


def test_rerank_evidence_handles_empty_evidence():
    results = rerank_evidence(
        query_text="test query",
        evidence=[],
    )

    assert results == []


def test_rerank_evidence_rejects_empty_query():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        rerank_evidence(
            query_text=" ",
            evidence=[{"content": "sample"}],
        )


def test_rerank_evidence_rejects_invalid_top_k():
    with pytest.raises(ValueError, match="top_k must be at least 1"):
        rerank_evidence(
            query_text="test query",
            evidence=[{"content": "sample"}],
            top_k=0,
        )


def test_rerank_evidence_preserves_original_fields():
    evidence = [
        {
            "evidence_type": "code_chunk",
            "chunk_id": 10,
            "file_path": "auth.py",
            "content": "authenticate_user()",
            "retrieval_sources": ["semantic", "bm25"],
        }
    ]

    mock_model = MagicMock()
    mock_model.predict.return_value = [0.85]

    with patch(
        "app.services.cross_encoder_reranker.get_reranker",
        return_value=mock_model,
    ):
        results = rerank_evidence(
            query_text="authentication",
            evidence=evidence,
        )

    assert results[0]["chunk_id"] == 10
    assert results[0]["retrieval_sources"] == ["semantic", "bm25"]
    assert results[0]["rerank_score"] == pytest.approx(0.85)

def test_reranker_includes_symbol_metadata():
    evidence = [
        {
            "evidence_type": "code_chunk",
            "file_path": "auth.py",
            "symbol_name": "HTTPBasicAuth",
            "symbol_type": "class",
            "content": "Handles HTTP basic authentication.",
        }
    ]

    mock_model = MagicMock()
    mock_model.predict.return_value = [0.95]

    with patch(
        "app.services.cross_encoder_reranker.get_reranker",
        return_value=mock_model,
    ):
        results = rerank_evidence(
            query_text="HTTPBasicAuth",
            evidence=evidence,
        )

    model_input = mock_model.predict.call_args[0][0]
    context = model_input[0][1]

    assert "Symbol: HTTPBasicAuth" in context
    assert "Symbol type: class" in context
    assert results[0]["symbol_name"] == "HTTPBasicAuth"