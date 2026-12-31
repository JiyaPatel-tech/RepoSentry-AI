
from sqlalchemy.orm import Session

from app.reposentry_models import CodeChunk
from app.services.embedding_service import generate_embedding


def save_chunk_embedding(
    db: Session,
    chunk_id: int,
) -> CodeChunk:
    """
    Generate and save an embedding for an existing code chunk.
    """

    chunk = db.get(CodeChunk, chunk_id)

    if chunk is None:
        raise ValueError(f"Code chunk {chunk_id} not found.")

    embedding = generate_embedding(chunk.content)

    chunk.embedding = embedding

    db.commit()
    db.refresh(chunk)

    return chunk


def save_missing_embeddings(
    db: Session,
    repository_id: int,
) -> int:
    """
    Generate embeddings for code chunks that do not have one yet.
    """

    chunks = (
        db.query(CodeChunk)
        .filter(
            CodeChunk.repository_id == repository_id,
            CodeChunk.embedding.is_(None),
        )
        .all()
    )

    if not chunks:
        return 0

    embeddings = [
        generate_embedding(chunk.content)
        for chunk in chunks
    ]

    for chunk, embedding in zip(chunks, embeddings):
        chunk.embedding = embedding

    db.commit()

    return len(chunks)
