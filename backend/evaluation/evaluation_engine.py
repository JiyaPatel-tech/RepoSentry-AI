
import math
import time
from collections import defaultdict
from typing import Any, Callable


def normalize_path(path: str) -> str:
    """Normalize repository-relative file paths."""

    normalized = path.replace("\\", "/")

    while normalized.startswith("./"):
        normalized = normalized[2:]

    return normalized.rstrip("/")


def normalize_function_identity(
    file_path: str,
    symbol_name: str,
) -> tuple[str, str]:
    """Create a normalized function identity."""

    return (
        normalize_path(file_path),
        symbol_name.strip(),
    )


def extract_ranked_files(
    evidence: list[dict[str, Any]],
) -> list[str]:
    """Extract unique file paths in evidence ranking order."""

    ranked_files = []
    seen_files = set()

    for item in evidence:
        file_path = item.get("file_path")

        if not isinstance(file_path, str) or not file_path.strip():
            continue

        normalized_path = normalize_path(file_path)

        if normalized_path and normalized_path not in seen_files:
            seen_files.add(normalized_path)
            ranked_files.append(normalized_path)

    return ranked_files


def extract_ranked_functions(
    evidence: list[dict[str, Any]],
) -> list[tuple[str, str]]:
    """Extract unique function identities in ranking order."""

    ranked_functions = []
    seen_functions = set()

    for item in evidence:
        if item.get("evidence_type") != "code_chunk":
            continue

        if item.get("symbol_type") != "function":
            continue

        file_path = item.get("file_path")
        symbol_name = item.get("symbol_name")

        if (
            not isinstance(file_path, str)
            or not file_path.strip()
            or not isinstance(symbol_name, str)
            or not symbol_name.strip()
        ):
            continue

        identity = normalize_function_identity(
            file_path,
            symbol_name,
        )

        if identity not in seen_functions:
            seen_functions.add(identity)
            ranked_functions.append(identity)

    return ranked_functions


def recall_at_k(
    retrieved: list[Any],
    relevant: set[Any],
    k: int,
) -> float:
    """Calculate Recall@K."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    if not relevant:
        return 0.0

    retrieved_at_k = set(retrieved[:k])

    return len(retrieved_at_k & relevant) / len(relevant)


def reciprocal_rank(
    retrieved: list[Any],
    relevant: set[Any],
) -> float:
    """Calculate reciprocal rank of the first relevant result."""

    for rank, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / rank

    return 0.0


def ndcg_at_k(
    retrieved: list[Any],
    relevant: set[Any],
    k: int,
) -> float:
    """Calculate binary-relevance nDCG@K."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    if not relevant:
        return 0.0

    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, item in enumerate(retrieved[:k], start=1)
        if item in relevant
    )

    ideal_relevant = min(len(relevant), k)

    idcg = sum(
        1.0 / math.log2(rank + 1)
        for rank in range(1, ideal_relevant + 1)
    )

    return dcg / idcg if idcg else 0.0


def evaluate_query(
    query_item: dict[str, Any],
    retrieval_function: Callable[[str], list[dict[str, Any]]],
    k: int = 5,
) -> dict[str, Any]:
    """Evaluate one benchmark query against retrieval evidence."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    query = query_item["query"]
    relevance_type = query_item["relevance_type"]

    start_time = time.perf_counter()
    evidence = retrieval_function(query)
    latency = time.perf_counter() - start_time

    if relevance_type == "file":
        retrieved = extract_ranked_files(evidence)

        relevant = {
            normalize_path(path)
            for path in query_item["relevant_files"]
        }

    elif relevance_type == "function":
        retrieved = extract_ranked_functions(evidence)

        relevant = {
            normalize_function_identity(
                function["file_path"],
                function["symbol_name"],
            )
            for function in query_item["relevant_functions"]
        }

    else:
        raise ValueError(
            f"Unsupported relevance type: {relevance_type}"
        )

    return {
        "query": query,
        "relevance_type": relevance_type,
        "retrieved_count": len(retrieved),
        "relevant_count": len(relevant),
        "recall_at_k": recall_at_k(retrieved, relevant, k),
        "mrr": reciprocal_rank(retrieved, relevant),
        "ndcg_at_k": ndcg_at_k(retrieved, relevant, k),
        "latency_seconds": latency,
        "retrieved": retrieved,
    }


def evaluate_benchmark(
    benchmark: dict[str, Any],
    retrieval_function: Callable[[str], list[dict[str, Any]]],
    k: int = 5,
) -> dict[str, Any]:
    """Evaluate all queries in a benchmark and aggregate metrics."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    query_results = [
        evaluate_query(
            query_item=item,
            retrieval_function=retrieval_function,
            k=k,
        )
        for item in benchmark["queries"]
    ]

    total_queries = len(query_results)

    if not total_queries:
        raise ValueError("Benchmark contains no queries.")

    return {
        "repository_id": benchmark["repository_id"],
        "index_version": benchmark["index_version"],
        "queries_evaluated": total_queries,
        "mean_recall_at_k": sum(
            result["recall_at_k"] for result in query_results
        ) / total_queries,
        "mean_mrr": sum(
            result["mrr"] for result in query_results
        ) / total_queries,
        "mean_ndcg_at_k": sum(
            result["ndcg_at_k"] for result in query_results
        ) / total_queries,
        "average_latency_seconds": sum(
            result["latency_seconds"] for result in query_results
        ) / total_queries,
        "query_results": query_results,
    }
