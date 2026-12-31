
from functools import lru_cache

from sentence_transformers import CrossEncoder


MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache(maxsize=1)
def get_reranker():
    """Load the cross-encoder once and reuse it."""
    return CrossEncoder(MODEL_NAME)


def rerank_evidence(
    query_text: str,
    evidence: list[dict],
    top_k: int = 5,
) -> list[dict]:
    """Rerank retrieved evidence using cross-encoder relevance scores."""

    if not query_text or not query_text.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    if not evidence:
        return []

    pairs = []

    for item in evidence:
        content = (
            item.get("content")
            or item.get("diff")
            or item.get("description")
            or ""
        )

        context_parts = [
            f"File: {item.get('file_path', '')}"
        ]

        if item.get("symbol_name"):
            context_parts.append(
                f"Symbol: {item['symbol_name']}"
            )

        if item.get("symbol_type"):
            context_parts.append(
                f"Symbol type: {item['symbol_type']}"
            )

        context_parts.extend([
            f"Evidence type: {item.get('evidence_type', '')}",
            f"Content: {content}",
        ])

        pairs.append((query_text, "\n".join(context_parts)))

    reranker = get_reranker()
    scores = reranker.predict(pairs)

    ranked_evidence = []

    for item, score in zip(evidence, scores):
        result = dict(item)
        result["rerank_score"] = float(score)
        result["ranking_method"] = "cross_encoder"
        ranked_evidence.append(result)

    ranked_evidence.sort(
        key=lambda item: item["rerank_score"],
        reverse=True,
    )

    return ranked_evidence[:top_k]
