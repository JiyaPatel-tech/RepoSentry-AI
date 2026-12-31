
from functools import lru_cache

from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """
    Load the embedding model once and reuse it.
    """
    return SentenceTransformer(MODEL_NAME)


def generate_embedding(text: str) -> list[float]:
    """
    Convert text into a 384-dimensional embedding vector.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input text cannot be empty.")

    model = get_embedding_model()

    embedding = model.encode(
        text,
        normalize_embeddings=True,
    )

    vector = embedding.tolist()

    if len(vector) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, "
            f"received {len(vector)}."
        )

    return vector


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Convert multiple text inputs into embedding vectors.
    """
    if not texts:
        return []

    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("All input texts must be non-empty strings.")

    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    vectors = embeddings.tolist()

    if any(len(vector) != EMBEDDING_DIMENSION for vector in vectors):
        raise ValueError("One or more embeddings have an invalid dimension.")

    return vectors
