import re

from sqlalchemy.orm import Session
from rank_bm25 import BM25Okapi

from app.reposentry_models import CodeChunk


def tokenize_code(text: str) -> list[str]:
    """Tokenize source code and queries for BM25 retrieval."""

    tokens = re.findall(
        r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+",
        text.lower(),
    )

    expanded_tokens = []

    for token in tokens:
        expanded_tokens.append(token)
        expanded_tokens.extend(
            part for part in token.split("_") if part
        )

    return expanded_tokens


def search_bm25_chunks(
    db: Session,
    query_text: str,
    repository_id: int,
    top_k: int = 5,
    index_version: str | None = "legacy",
) -> list[tuple[CodeChunk, float]]:
    """Retrieve code chunks using BM25 keyword relevance."""

    if not query_text or not query_text.strip():
        raise ValueError("Search query cannot be empty.")

    if repository_id < 1:
        raise ValueError("Repository ID must be positive.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    filters = [
        CodeChunk.repository_id == repository_id
    ]

    if index_version is not None:
        filters.append(
            CodeChunk.index_version == index_version
        )

    chunks = db.query(CodeChunk).filter(*filters).all()

    if not chunks:
        return []

    documents = [
        tokenize_code(
            f"{chunk.file_path} {chunk.language} {chunk.content}"
        )
        for chunk in chunks
    ]

    # Avoid division by zero when all documents are empty.
    if not any(documents):
        return []

    query_tokens = tokenize_code(query_text)

    if not query_tokens:
        return []

    bm25 = BM25Okapi(documents)
    scores = bm25.get_scores(query_tokens)

    ranked_results = sorted(
        zip(chunks, scores, documents),
        key=lambda item: float(item[1]),
        reverse=True,
    )

    query_token_set = set(query_tokens)

    matched_results = [
        (chunk, float(score))
        for chunk, score, document in ranked_results
        if query_token_set.intersection(document)
    ]

    return matched_results[:top_k]
