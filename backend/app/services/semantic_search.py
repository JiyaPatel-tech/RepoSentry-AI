
from sqlalchemy.orm import Session

from app.reposentry_models import CodeChunk
from app.services.embedding_service import generate_embedding



def search_similar_chunks(
    db: Session,
    query_text: str,
    repository_id: int | None = None,
    top_k: int = 5,
    index_version: str | None = "legacy",
) -> list[tuple[CodeChunk, float]]:
    """
    Find code chunks semantically similar to a developer's question.

    index_version:
        "legacy" - search the original index (default).
        "ast_v1" - search structure-aware AST chunks.
        None - search all index generations.
    """

    if not query_text or not query_text.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    query_embedding = generate_embedding(query_text)

    distance = CodeChunk.embedding.cosine_distance(query_embedding)

    query = db.query(CodeChunk, distance.label("distance")).filter(
        CodeChunk.embedding.is_not(None)
    )

    if repository_id is not None:
        query = query.filter(
            CodeChunk.repository_id == repository_id
        )

    if index_version is not None:
        query = query.filter(
            CodeChunk.index_version == index_version
        )

    results = (
        query
        .order_by(distance)
        .limit(top_k)
        .all()
    )

    return [
        (chunk, 1.0 - float(distance_value))
        for chunk, distance_value in results
    ]
