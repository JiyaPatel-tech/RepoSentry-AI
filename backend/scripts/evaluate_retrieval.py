
import sys
from pathlib import Path

import math
import time

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal
from app.services.evidence_retriever import retrieve_evidence
from app.services.cross_encoder_reranker import get_reranker


REPOSITORY_ID = 5
TOP_K = 5

# Initial file-level relevance labels for the Requests codebase.
BENCHMARK = [
    {
        "query": "How does HTTPBasicAuth encode username and password?",
        "relevant_files": ["src/requests/auth.py"],
    },
    {
        "query": "How are cookies stored and managed across sessions?",
        "relevant_files": [
            "src/requests/cookies.py",
            "src/requests/sessions.py",
        ],
    },
    {
        "query": "How does Requests handle HTTP redirects?",
        "relevant_files": ["src/requests/sessions.py"],
    },
    {
        "query": "How is SSL certificate verification configured?",
        "relevant_files": [
            "src/requests/adapters.py",
            "src/requests/certs.py",
        ],
    },
    {
        "query": "How are URL query parameters encoded?",
        "relevant_files": [
            "src/requests/models.py",
            "src/requests/utils.py",
        ],
    },
    {
        "query": "How are HTTP request headers and request bodies prepared?",
        "relevant_files": ["src/requests/models.py"],
    },
    {
        "query": "How does Requests manage connection pooling?",
        "relevant_files": ["src/requests/adapters.py"],
    },
    {
        "query": "How are HTTP exceptions and connection errors handled?",
        "relevant_files": ["src/requests/exceptions.py"],
    },
    {
        "query": "How are request and response hooks implemented?",
        "relevant_files": ["src/requests/hooks.py"],
    },
    {
        "query": "Where are HTTP status code constants defined?",
        "relevant_files": ["src/requests/status_codes.py"],
    },
]


def normalize_path(path):
    return path.replace("\\", "/").lstrip("./")


def recall_at_k(retrieved, relevant):
    if not relevant:
        return 0.0

    return len(set(retrieved) & set(relevant)) / len(set(relevant))


def reciprocal_rank(retrieved, relevant):
    for rank, path in enumerate(retrieved, start=1):
        if path in relevant:
            return 1.0 / rank

    return 0.0


def ndcg_at_k(retrieved, relevant, k):
    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, path in enumerate(retrieved[:k], start=1)
        if path in relevant
    )

    ideal_relevant = min(len(relevant), k)

    idcg = sum(
        1.0 / math.log2(rank + 1)
        for rank in range(1, ideal_relevant + 1)
    )

    return dcg / idcg if idcg else 0.0


def evaluate(index_version: str):
    db = SessionLocal()

    recalls = []
    mrr_scores = []
    ndcg_scores = []
    latencies = []

    try:
        for index, item in enumerate(BENCHMARK, start=1):
            start = time.perf_counter()

            results = retrieve_evidence(
                db=db,
                query_text=item["query"],
                repository_id=REPOSITORY_ID,
                top_k=TOP_K,
                index_version=index_version,
            )

            latency = time.perf_counter() - start

            # Keep unique file paths in ranking order.
            retrieved_files = []

            for result in results:
                path = result.get("file_path")

                if not path:
                    continue

                path = normalize_path(path)

                if path not in retrieved_files:
                    retrieved_files.append(path)

            relevant_files = {
                normalize_path(path)
                for path in item["relevant_files"]
            }

            recall = recall_at_k(
                retrieved_files,
                relevant_files,
            )

            mrr = reciprocal_rank(
                retrieved_files,
                relevant_files,
            )

            ndcg = ndcg_at_k(
                retrieved_files,
                relevant_files,
                TOP_K,
            )

            recalls.append(recall)
            mrr_scores.append(mrr)
            ndcg_scores.append(ndcg)
            latencies.append(latency)

            print(f"\nQuery {index}: {item['query']}")
            print("Retrieved:", retrieved_files)
            print(f"Recall@{TOP_K}: {recall:.4f}")
            print(f"MRR: {mrr:.4f}")
            print(f"nDCG@{TOP_K}: {ndcg:.4f}")
            print(f"Latency: {latency:.3f}s")

        total = len(BENCHMARK)

        print("\n========== EVALUATION SUMMARY ==========")
        print(f"Queries evaluated: {total}")
        print(f"Mean Recall@{TOP_K}: {sum(recalls) / total:.4f}")
        print(f"Mean MRR: {sum(mrr_scores) / total:.4f}")
        print(f"Mean nDCG@{TOP_K}: {sum(ndcg_scores) / total:.4f}")
        print(f"Average latency: {sum(latencies) / total:.3f}s")

    finally:
        db.close()


if __name__ == "__main__":
    for version in ["legacy", "ast_v1", "ast_v2"]:
        print(f"\n\n{'#' * 60}")
        print(f"EVALUATING INDEX: {version}")
        print(f"{'#' * 60}")

        get_reranker()
        evaluate(version)
