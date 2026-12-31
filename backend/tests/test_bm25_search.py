
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.bm25_search import (
    tokenize_code,
    search_bm25_chunks,
)


def test_tokenize_code_preserves_identifiers():
    tokens = tokenize_code("user_authentication")

    assert "user_authentication" in tokens
    assert "user" in tokens
    assert "authentication" in tokens


def test_search_bm25_returns_relevant_chunks():
    db = MagicMock()

    chunks = [
        SimpleNamespace(
            id=1,
            repository_id=5,
            file_path="auth.py",
            language="python",
            content="def authenticate_user(token): return validate_token(token)",
        ),
        SimpleNamespace(
            id=2,
            repository_id=5,
            file_path="database.py",
            language="python",
            content="def connect_database(): return connection",
        ),
        SimpleNamespace(
            id=3,
            repository_id=5,
            file_path="utils.py",
            language="python",
            content="def format_date(value): return str(value)",
        ),
    ]

    db.query.return_value.filter.return_value.all.return_value = chunks

    results = search_bm25_chunks(
        db=db,
        query_text="authenticate user token",
        repository_id=5,
        top_k=2,
    )

    assert len(results) == 1
    assert results[0][0].id == 1
    assert results[0][1] > 0


def test_search_bm25_returns_empty_for_no_chunks():
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = []

    results = search_bm25_chunks(
        db=db,
        query_text="authentication",
        repository_id=5,
    )

    assert results == []


def test_search_bm25_rejects_empty_query():
    db = MagicMock()

    with pytest.raises(ValueError):
        search_bm25_chunks(db, "", 5)


def test_search_bm25_rejects_invalid_repository():
    db = MagicMock()

    with pytest.raises(ValueError):
        search_bm25_chunks(db, "authentication", 0)


def test_search_bm25_rejects_invalid_top_k():
    db = MagicMock()

    with pytest.raises(ValueError):
        search_bm25_chunks(db, "authentication", 5, 0)
