
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from app.services.evidence_retriever import (
    retrieve_evidence,
    reciprocal_rank_score,
    select_diverse_evidence,
)

from app.services.evidence_retriever import (
    retrieve_evidence,
    reciprocal_rank_score,
)


def make_chunk(chunk_id, content="sample code"):
    return SimpleNamespace(
        id=chunk_id,
        repository_id=5,
        file_path=f"file_{chunk_id}.py",
        start_line=1,
        end_line=10,
        content=content,
    )


def fake_rerank_evidence(query_text, evidence, top_k=5):
    """Simulate cross-encoder scoring using the RRF scores."""
    ranked = [
        {
            **item,
            "rerank_score": float(item.get("rrf_score", 0.0)),
        }
        for item in evidence
    ]

    ranked.sort(
        key=lambda item: item["rerank_score"],
        reverse=True,
    )

    return ranked[:top_k]


def test_reciprocal_rank_score():
    assert reciprocal_rank_score(1) == pytest.approx(1 / 61)
    assert reciprocal_rank_score(2) == pytest.approx(1 / 62)


@patch(
    "app.services.evidence_retriever.rerank_evidence",
    side_effect=fake_rerank_evidence,
)
@patch("app.services.evidence_retriever.retrieve_git_evidence")
@patch("app.services.evidence_retriever.search_bm25_chunks")
@patch("app.services.evidence_retriever.search_similar_chunks")
def test_semantic_and_bm25_results_are_merged(
    mock_semantic,
    mock_bm25,
    mock_git,
    mock_reranker,
):
    chunk = make_chunk(1)

    mock_semantic.return_value = [(chunk, 0.9)]
    mock_bm25.return_value = [(chunk, 4.5)]
    mock_git.return_value = []

    results = retrieve_evidence(
        db=SimpleNamespace(),
        query_text="authentication token",
        repository_id=5,
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["chunk_id"] == 1
    assert results[0]["retrieval_sources"] == ["semantic", "bm25"]

    assert results[0]["rrf_score"] == pytest.approx(
        (1 / 61) + (1 / 61),
        abs=1e-6,
    )

    assert results[0]["ranking_method"] == "cross_encoder"


@patch(
    "app.services.evidence_retriever.rerank_evidence",
    side_effect=fake_rerank_evidence,
)
@patch("app.services.evidence_retriever.retrieve_git_evidence")
@patch("app.services.evidence_retriever.search_bm25_chunks")
@patch("app.services.evidence_retriever.search_similar_chunks")
def test_git_evidence_is_included(
    mock_semantic,
    mock_bm25,
    mock_git,
    mock_reranker,
):
    mock_semantic.return_value = []
    mock_bm25.return_value = []

    mock_git.return_value = [
        {
            "evidence_type": "git_change",
            "commit_hash": "abc123",
            "file_path": "auth.py",
            "relevance_score": 3.0,
        }
    ]

    results = retrieve_evidence(
        db=SimpleNamespace(),
        query_text="authentication",
        repository_id=5,
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["commit_hash"] == "abc123"
    assert results[0]["retrieval_sources"] == ["git"]
    assert results[0]["ranking_method"] == "cross_encoder"


@patch(
    "app.services.evidence_retriever.rerank_evidence",
    side_effect=fake_rerank_evidence,
)
@patch("app.services.evidence_retriever.retrieve_git_evidence")
@patch("app.services.evidence_retriever.search_bm25_chunks")
@patch("app.services.evidence_retriever.search_similar_chunks")
def test_results_are_sorted_by_rrf_score(
    mock_semantic,
    mock_bm25,
    mock_git,
    mock_reranker,
):
    chunk1 = make_chunk(1)
    chunk2 = make_chunk(2)

    mock_semantic.return_value = [
        (chunk1, 0.9),
        (chunk2, 0.8),
    ]

    mock_bm25.return_value = [
        (chunk2, 4.0),
        (chunk1, 2.0),
    ]

    mock_git.return_value = []

    results = retrieve_evidence(
        db=SimpleNamespace(),
        query_text="authentication",
        repository_id=5,
        top_k=5,
    )

    assert len(results) == 2

    assert results[0]["rrf_score"] == pytest.approx(
        (1 / 61) + (1 / 62),
        abs=1e-6,
    )

    assert results[1]["rrf_score"] == pytest.approx(
        (1 / 62) + (1 / 61),
        abs=1e-6,
    )


def test_retrieve_evidence_rejects_empty_query():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        retrieve_evidence(
            db=SimpleNamespace(),
            query_text=" ",
            repository_id=5,
        )


def test_retrieve_evidence_rejects_invalid_repository():
    with pytest.raises(ValueError, match="Repository ID must be positive"):
        retrieve_evidence(
            db=SimpleNamespace(),
            query_text="authentication",
            repository_id=0,
        )


def test_retrieve_evidence_rejects_invalid_top_k():
    with pytest.raises(ValueError, match="top_k must be at least 1"):
        retrieve_evidence(
            db=SimpleNamespace(),
            query_text="authentication",
            repository_id=5,
            top_k=0,
        )

def test_select_diverse_evidence_allows_five_chunks_per_file():
    evidence = [
        {
            "evidence_type": "code_chunk",
            "file_path": "src/batch_segmentation.py",
            "chunk_id": chunk_id,
        }
        for chunk_id in range(1, 8)
    ]

    results = select_diverse_evidence(
        evidence=evidence,
        top_k=7,
        max_chunks_per_file=5,
    )

    assert len(results) == 5
    assert [item["chunk_id"] for item in results] == [
        1, 2, 3, 4, 5
    ]