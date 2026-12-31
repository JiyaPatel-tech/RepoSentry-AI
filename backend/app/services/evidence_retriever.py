
from sqlalchemy.orm import Session
from app.reposentry_models import CodeChunk

from app.services.semantic_search import search_similar_chunks
from app.services.bm25_search import search_bm25_chunks
from app.services.git_evidence_retriever import retrieve_git_evidence
from app.services.cross_encoder_reranker import rerank_evidence


RRF_K = 60
CANDIDATE_MULTIPLIER = 3


def expand_function_evidence(
    db: Session,
    evidence: list[dict],
    max_functions: int = 5,
    max_chunks_per_function: int = 10,
) -> list[dict]:
    """
    Retrieve all indexed chunks belonging to selected functions.

    Function identity is scoped by repository, file, symbol name,
    symbol type, and index version.
    """

    expanded_evidence = list(evidence)

    existing_chunk_ids = {
        item.get("chunk_id")
        for item in evidence
        if item.get("evidence_type") == "code_chunk"
    }

    selected_functions = []
    seen_functions = set()

    for item in evidence:
        if item.get("evidence_type") != "code_chunk":
            continue

        symbol_name = item.get("symbol_name")
        symbol_type = item.get("symbol_type")

        if not symbol_name or symbol_type != "function":
            continue

        function_identity = (
            item.get("repository_id"),
            item.get("file_path"),
            symbol_name,
            symbol_type,
            item.get("index_version"),
        )

        if function_identity in seen_functions:
            continue

        seen_functions.add(function_identity)
        selected_functions.append(function_identity)

        if len(selected_functions) >= max_functions:
            break

    for (
        function_repository_id,
        file_path,
        symbol_name,
        symbol_type,
        index_version,
    ) in selected_functions:

        filters = [
            CodeChunk.repository_id == function_repository_id,
            CodeChunk.file_path == file_path,
            CodeChunk.symbol_name == symbol_name,
            CodeChunk.symbol_type == symbol_type,
        ]

        if index_version is not None:
            filters.append(
                CodeChunk.index_version == index_version
            )

        function_chunks = (
            db.query(CodeChunk)
            .filter(*filters)
            .order_by(CodeChunk.start_line.asc())
            .limit(max_chunks_per_function)
            .all()
        )

        for chunk in function_chunks:
            if chunk.id in existing_chunk_ids:
                continue

            expanded_evidence.append({
                "evidence_type": "code_chunk",
                "chunk_id": chunk.id,
                "repository_id": chunk.repository_id,
                "file_path": chunk.file_path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "content": chunk.content,
                "symbol_name": getattr(chunk, "symbol_name", None),
                "symbol_type": getattr(chunk, "symbol_type", None),
                "index_version": getattr(chunk, "index_version", None),
                "rrf_score": 0.0,
                "retrieval_sources": ["function_expansion"],
            })

            existing_chunk_ids.add(chunk.id)

    return expanded_evidence


def reciprocal_rank_score(rank: int) -> float:
    """Calculate the Reciprocal Rank Fusion score for a result."""
    return 1.0 / (RRF_K + rank)


def select_diverse_evidence(
    evidence: list[dict],
    top_k: int,
    max_chunks_per_file: int = 5,
) -> list[dict]:
    """Limit repeated code chunks from the same file."""

    selected = []
    file_counts = {}

    for item in evidence:
        if item.get("evidence_type") != "code_chunk":
            selected.append(item)
        else:
            file_path = item.get("file_path", "")
            count = file_counts.get(file_path, 0)

            if count >= max_chunks_per_file:
                continue

            selected.append(item)
            file_counts[file_path] = count + 1

        if len(selected) == top_k:
            break

    return selected


def retrieve_evidence(
    db: Session,
    query_text: str,
    repository_id: int,
    top_k: int = 5,
    index_version: str | None = "legacy",
) -> list[dict]:
    """
    Retrieve semantic, BM25, and Git evidence.
    Combine rankings using RRF and rerank with a cross-encoder.
    """

    if not query_text or not query_text.strip():
        raise ValueError("Search query cannot be empty.")

    if repository_id < 1:
        raise ValueError("Repository ID must be positive.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    if index_version not in (None, "legacy", "ast_v1", "ast_v2"):
        raise ValueError("Unsupported index version.")

    # Retrieve more candidates than the final requested result count.
    candidate_k = top_k * CANDIDATE_MULTIPLIER

    fused_evidence = {}

    # 1. Semantic retrieval.
    semantic_results = search_similar_chunks(
        db=db,
        query_text=query_text,
        repository_id=repository_id,
        top_k=candidate_k,
        index_version=index_version,
    )

    for rank, (chunk, similarity) in enumerate(
        semantic_results, start=1
    ):
        key = ("code_chunk", chunk.id)

        fused_evidence[key] = {
            "evidence_type": "code_chunk",
            "chunk_id": chunk.id,
            "repository_id": chunk.repository_id,
            "file_path": chunk.file_path,
            "start_line": chunk.start_line,
            "end_line": chunk.end_line,
            "content": chunk.content,
            "symbol_name": getattr(chunk, "symbol_name", None),
            "symbol_type": getattr(chunk, "symbol_type", None),
            "index_version": getattr(chunk, "index_version", None),
            "similarity": round(float(similarity), 4),
            "rrf_score": reciprocal_rank_score(rank),
            "retrieval_sources": ["semantic"],
        }

    # 2. BM25 keyword retrieval.
    bm25_results = search_bm25_chunks(
        db=db,
        query_text=query_text,
        repository_id=repository_id,
        top_k=candidate_k,
        index_version=index_version,
    )

    for rank, (chunk, bm25_score) in enumerate(
        bm25_results, start=1
    ):
        key = ("code_chunk", chunk.id)
        score = reciprocal_rank_score(rank)

        if key in fused_evidence:
            fused_evidence[key]["rrf_score"] += score

            if "bm25" not in fused_evidence[key]["retrieval_sources"]:
                fused_evidence[key]["retrieval_sources"].append("bm25")

            fused_evidence[key]["bm25_score"] = round(
                float(bm25_score), 4
            )

        else:
            fused_evidence[key] = {
                "evidence_type": "code_chunk",
                "chunk_id": chunk.id,
                "repository_id": chunk.repository_id,
                "file_path": chunk.file_path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "content": chunk.content,
                "symbol_name": getattr(chunk, "symbol_name", None),
                "symbol_type": getattr(chunk, "symbol_type", None),
                "index_version": getattr(chunk, "index_version", None),
                "bm25_score": round(float(bm25_score), 4),
                "rrf_score": score,
                "retrieval_sources": ["bm25"],
            }

    # 3. Git history retrieval.
    git_results = retrieve_git_evidence(
        db=db,
        query_text=query_text,
        repository_id=repository_id,
        top_k=candidate_k,
    )

    for rank, item in enumerate(git_results, start=1):
        identity = (
            item.get("commit_hash"),
            item.get("file_path"),
        )

        key = ("git", *identity)

        if key in fused_evidence:
            continue

        evidence_item = dict(item)
        original_score = evidence_item.get("relevance_score", 0.0)

        evidence_item["git_relevance_score"] = round(
            float(original_score), 4
        )
        evidence_item["rrf_score"] = reciprocal_rank_score(rank)
        evidence_item["retrieval_sources"] = ["git"]

        fused_evidence[key] = evidence_item

    # 4. Sort candidates by their combined RRF score.
    evidence = list(fused_evidence.values())

    evidence.sort(
        key=lambda item: item["rrf_score"],
        reverse=True,
    )

    # Preserve RRF scores for evaluation.
    for item in evidence:
        item["rrf_score"] = round(item["rrf_score"], 6)

    # 5. Expand relevant function-level evidence.
    evidence = expand_function_evidence(
        db=db,
        evidence=evidence,
        max_functions=5,
        max_chunks_per_function=10,
    )

    # No evidence available for this repository.
    if not evidence:
        return []

    # 6. Rerank candidates using the cross-encoder.
    reranked_evidence = rerank_evidence(
        query_text=query_text,
        evidence=evidence,
        top_k=len(evidence),
    )

    for item in reranked_evidence:
        item["ranking_method"] = "cross_encoder"

    # 7. Select diverse evidence across files.
    reranked_evidence = select_diverse_evidence(
        evidence=reranked_evidence,
        top_k=top_k,
        max_chunks_per_file=5,
    )

    return reranked_evidence
