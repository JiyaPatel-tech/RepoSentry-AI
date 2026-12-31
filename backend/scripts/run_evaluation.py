
import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal
from app.services.evidence_retriever import retrieve_evidence
from app.services.cross_encoder_reranker import get_reranker

from evaluation.benchmark_loader import load_benchmark
from evaluation.evaluation_engine import evaluate_benchmark


def run_evaluation(
    benchmark_path: str | Path,
    top_k: int = 5,
) -> dict:
    """Run retrieval evaluation using a benchmark configuration."""

    benchmark = load_benchmark(benchmark_path)

    db = SessionLocal()

    try:
        get_reranker()

        repository_id = benchmark["repository_id"]
        index_version = benchmark["index_version"]

        def retrieval_function(query: str) -> list[dict]:
            return retrieve_evidence(
                db=db,
                query_text=query,
                repository_id=repository_id,
                top_k=top_k,
                index_version=index_version,
            )

        results = evaluate_benchmark(
            benchmark=benchmark,
            retrieval_function=retrieval_function,
            k=top_k,
        )

        return results

    finally:
        db.close()


def print_results(results: dict) -> None:
    """Print a readable evaluation report."""

    top_k = results["top_k"]

    print("\n========== RETRIEVAL EVALUATION ==========")
    print(f"Repository ID: {results['repository_id']}")
    print(f"Index version: {results['index_version']}")
    print(f"Queries evaluated: {results['queries_evaluated']}")

    print("\n---------- PER-QUERY RESULTS ----------")

    for index, item in enumerate(
        results["query_results"],
        start=1,
    ):
        print(f"\nQuery {index}: {item['query']}")
        print(f"Relevance type: {item['relevance_type']}")
        print(f"Retrieved evidence: {item['retrieved_count']}")
        print(f"Relevant labels: {item['relevant_count']}")
        print(
            f"Recall@{top_k}: "
            f"{item['recall_at_k']:.4f}"
        )
        print(f"MRR: {item['mrr']:.4f}")
        print(
            f"nDCG@{top_k}: "
            f"{item['ndcg_at_k']:.4f}"
        )
        print(
            f"Latency: "
            f"{item['latency_seconds']:.3f}s"
        )

    print("\n---------- AGGREGATE RESULTS ----------")
    print(
        f"Mean Recall@{top_k}: "
        f"{results['mean_recall_at_k']:.4f}"
    )
    print(f"Mean MRR: {results['mean_mrr']:.4f}")
    print(
        f"Mean nDCG@{top_k}: "
        f"{results['mean_ndcg_at_k']:.4f}"
    )
    print(
        f"Average latency: "
        f"{results['average_latency_seconds']:.3f}s"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Run repository-agnostic retrieval evaluation."
    )

    parser.add_argument(
        "--benchmark",
        required=True,
        help="Path to benchmark JSON file.",
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of ranked results used for evaluation.",
    )

    parser.add_argument(
        "--output",
        help="Optional path to save evaluation results as JSON.",
    )

    args = parser.parse_args()

    if args.top_k < 1:
        parser.error("--top-k must be at least 1.")

    results = run_evaluation(
        benchmark_path=args.benchmark,
        top_k=args.top_k,
    )

    results["top_k"] = args.top_k

    print_results(results)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with output_path.open("w", encoding="utf-8") as output_file:
            json.dump(
                results,
                output_file,
                indent=4,
            )

        print(f"\nResults saved to: {output_path}")


if __name__ == "__main__":
    main()
