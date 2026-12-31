
import pytest

from evaluation.evaluation_engine import (
    normalize_path,
    normalize_function_identity,
    extract_ranked_files,
    extract_ranked_functions,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k,
    evaluate_query,
    evaluate_benchmark,
)


def test_normalize_path():
    assert normalize_path(".\\src\\model.py") == "src/model.py"


def test_normalize_function_identity():
    assert normalize_function_identity(
        ".\\src\\model.py",
        " BloodCellCNN.forward ",
    ) == ("src/model.py", "BloodCellCNN.forward")


def test_extract_ranked_files_removes_duplicates():
    evidence = [
        {"file_path": "src/model.py"},
        {"file_path": "./src/model.py"},
        {"file_path": "src/train.py"},
        {"file_path": ""},
        {"file_path": None},
    ]

    assert extract_ranked_files(evidence) == [
        "src/model.py",
        "src/train.py",
    ]


def test_extract_ranked_functions_filters_invalid_evidence():
    evidence = [
        {
            "evidence_type": "code_chunk",
            "symbol_type": "function",
            "file_path": "src/model.py",
            "symbol_name": "BloodCellCNN.forward",
        },
        {
            "evidence_type": "code_chunk",
            "symbol_type": "function",
            "file_path": "./src/model.py",
            "symbol_name": "BloodCellCNN.forward",
        },
        {
            "evidence_type": "git_commit",
            "file_path": "src/model.py",
            "symbol_name": "BloodCellCNN.forward",
        },
        {
            "evidence_type": "code_chunk",
            "symbol_type": "module",
            "file_path": "src/model.py",
            "symbol_name": "module",
        },
        {
            "evidence_type": "code_chunk",
            "symbol_type": "function",
            "file_path": "src/train.py",
            "symbol_name": "train_one_epoch",
        },
    ]

    assert extract_ranked_functions(evidence) == [
        ("src/model.py", "BloodCellCNN.forward"),
        ("src/train.py", "train_one_epoch"),
    ]


def test_recall_at_k():
    retrieved = ["A", "B", "C", "D"]
    relevant = {"B", "D"}

    assert recall_at_k(retrieved, relevant, 2) == 0.5


def test_reciprocal_rank():
    retrieved = ["A", "B", "C"]
    relevant = {"B", "C"}

    assert reciprocal_rank(retrieved, relevant) == 0.5


def test_reciprocal_rank_returns_zero_when_no_match():
    assert reciprocal_rank(["A", "B"], {"C"}) == 0.0


def test_ndcg_at_k():
    retrieved = ["A", "B", "C"]
    relevant = {"B", "C"}

    expected = (
        1 / 2
        + 1 / 1.584962500721156
    ) / (
        1
        + 1 / 1.584962500721156
    )

    assert ndcg_at_k(retrieved, relevant, 3) == pytest.approx(
        expected
    )


def test_metrics_reject_invalid_k():
    with pytest.raises(ValueError, match="k must be at least 1"):
        recall_at_k(["A"], {"A"}, 0)

    with pytest.raises(ValueError, match="k must be at least 1"):
        ndcg_at_k(["A"], {"A"}, 0)


def test_evaluate_file_level_query():
    query_item = {
        "query": "How does authentication work?",
        "relevance_type": "file",
        "relevant_files": ["src/auth.py"],
    }

    def fake_retrieval(query):
        return [
            {"file_path": "src/main.py"},
            {"file_path": "src/auth.py"},
        ]

    result = evaluate_query(
        query_item,
        fake_retrieval,
        k=2,
    )

    assert result["recall_at_k"] == 1.0
    assert result["mrr"] == 0.5
    assert result["ndcg_at_k"] == pytest.approx(
        1 / 1.584962500721156
    )
    assert result["retrieved_count"] == 2


def test_evaluate_function_level_query():
    query_item = {
        "query": "How does the CNN classify images?",
        "relevance_type": "function",
        "relevant_functions": [
            {
                "file_path": "src/model.py",
                "symbol_name": "BloodCellCNN.forward",
            }
        ],
    }

    def fake_retrieval(query):
        return [
            {
                "evidence_type": "code_chunk",
                "symbol_type": "function",
                "file_path": "src/model.py",
                "symbol_name": "BloodCellCNN.__init__",
            },
            {
                "evidence_type": "code_chunk",
                "symbol_type": "function",
                "file_path": "src/model.py",
                "symbol_name": "BloodCellCNN.forward",
            },
        ]

    result = evaluate_query(
        query_item,
        fake_retrieval,
        k=2,
    )

    assert result["recall_at_k"] == 1.0
    assert result["mrr"] == 0.5
    assert result["retrieved_count"] == 2


def test_evaluate_benchmark_aggregates_metrics():
    benchmark = {
        "repository_id": 5,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "Authentication",
                "relevance_type": "file",
                "relevant_files": ["src/auth.py"],
            },
            {
                "query": "Sessions",
                "relevance_type": "file",
                "relevant_files": ["src/sessions.py"],
            },
        ],
    }

    def fake_retrieval(query):
        if query == "Authentication":
            return [
                {"file_path": "src/auth.py"}
            ]

        return [
            {"file_path": "src/main.py"},
            {"file_path": "src/sessions.py"},
        ]

    result = evaluate_benchmark(
        benchmark,
        fake_retrieval,
        k=2,
    )

    assert result["repository_id"] == 5
    assert result["index_version"] == "ast_v2"
    assert result["queries_evaluated"] == 2
    assert result["mean_recall_at_k"] == 1.0
    assert result["mean_mrr"] == 0.75
    assert result["mean_ndcg_at_k"] == pytest.approx(
        (1.0 + 1 / 1.584962500721156) / 2
    )


def test_evaluate_query_rejects_invalid_k():
    with pytest.raises(ValueError, match="k must be at least 1"):
        evaluate_query(
            {
                "query": "Authentication",
                "relevance_type": "file",
                "relevant_files": ["src/auth.py"],
            },
            lambda query: [],
            k=0,
        )
