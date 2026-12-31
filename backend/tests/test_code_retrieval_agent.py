
from unittest.mock import patch

from app.agents.code_retrieval_agent import (
    build_retrieval_queries,
    merge_retrieved_evidence,
    create_code_retrieval_agent,
)


def test_build_retrieval_queries_includes_original_question():
    question = (
        "Trace image acquisition, preprocessing, "
        "Grounding DINO and SAM segmentation."
    )

    queries = build_retrieval_queries(question)

    assert queries[0] == question
    assert len(queries) > 1
    assert len(queries) <= 8


def test_build_retrieval_queries_includes_iou_duplicate_suppression():
    question = (
        "Trace the image acquisition, object detection, "
        "segmentation, and detection filtering pipeline."
    )

    queries = build_retrieval_queries(question)

    iou_query = next(
        (
            query for query in queries
            if "calculate_box_iou" in query
        ),
        None,
    )

    assert iou_query is not None
    assert "intersection over union" in iou_query
    assert "duplicate suppression" in iou_query


def test_build_retrieval_queries_returns_empty_for_blank_question():
    assert build_retrieval_queries("   ") == []


def test_build_retrieval_queries_removes_duplicates():
    question = "Trace image acquisition and image acquisition."

    queries = build_retrieval_queries(question)

    assert len(queries) == len(set(queries))


def test_merge_retrieved_evidence_deduplicates_chunks():
    evidence_batches = [
        (
            "image acquisition",
            [
                {
                    "evidence_type": "code_chunk",
                    "chunk_id": 1,
                    "file_path": "src/collector.py",
                    "rrf_score": 0.02,
                    "retrieval_sources": ["semantic"],
                }
            ],
        ),
        (
            "image downloading",
            [
                {
                    "evidence_type": "code_chunk",
                    "chunk_id": 1,
                    "file_path": "src/collector.py",
                    "rrf_score": 0.03,
                    "retrieval_sources": ["bm25"],
                },
                {
                    "evidence_type": "code_chunk",
                    "chunk_id": 2,
                    "file_path": "src/downloader.py",
                    "rrf_score": 0.01,
                    "retrieval_sources": ["semantic"],
                },
            ],
        ),
    ]

    merged = merge_retrieved_evidence(evidence_batches)

    assert len(merged) == 2

    first_chunk = next(
        item for item in merged if item["chunk_id"] == 1
    )

    assert first_chunk["query_match_count"] == 2
    assert len(first_chunk["matched_queries"]) == 2
    assert first_chunk["rrf_score"] == 0.05
    assert set(first_chunk["retrieval_sources"]) == {
        "semantic",
        "bm25",
    }


def test_merge_retrieved_evidence_ignores_non_code_evidence():
    evidence_batches = [
        (
            "authentication",
            [
                {
                    "evidence_type": "git_commit",
                    "commit_hash": "abc123",
                },
                {
                    "evidence_type": "code_chunk",
                    "chunk_id": 1,
                },
            ],
        )
    ]

    merged = merge_retrieved_evidence(evidence_batches)

    assert len(merged) == 1
    assert merged[0]["chunk_id"] == 1



@patch("app.agents.code_retrieval_agent.retrieve_evidence")
def test_code_retrieval_agent_runs_multiple_queries(mock_retrieve):
    def fake_retrieve(**kwargs):
        chunk_id = mock_retrieve.call_count

        return [
            {
                "evidence_type": "code_chunk",
                "chunk_id": chunk_id,
                "file_path": f"src/file_{chunk_id}.py",
                "rrf_score": 0.02,
                "retrieval_sources": ["semantic"],
            }
        ]

    mock_retrieve.side_effect = fake_retrieve

    agent = create_code_retrieval_agent(db=None)

    result = agent(
        {
            "repository_id": 8,
            "question": "Trace image acquisition and Grounding DINO.",
        }
    )

    assert mock_retrieve.call_count > 1
    assert len(result["code_evidence"]) > 1
    assert result["execution_trace"] == ["code_retrieval_agent"]

def test_code_retrieval_agent_handles_missing_repository():
    agent = create_code_retrieval_agent(db=None)

    result = agent(
        {
            "question": "Trace image acquisition.",
        }
    )

    assert result["code_evidence"] == []
    assert "repository_id is missing" in result["errors"][0]
