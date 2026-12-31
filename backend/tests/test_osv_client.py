from unittest.mock import Mock, patch
from app.services import osv_client
from app.services.osv_client import (
    build_osv_queries,
    query_osv_batch,
    fetch_osv_advisory,
)
from app.database import SessionLocal
from app.reposentry_models import OSVAdvisoryCache
def clear_persistent_test_cache(advisory_id):
    db = SessionLocal()
    try:
        db.query(OSVAdvisoryCache).filter(
            OSVAdvisoryCache.advisory_id == advisory_id
        ).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()

def test_build_osv_queries():
    dependencies = [
        {
            "name": "requests",
            "ecosystem": "pypi",
            "resolved_version": "2.31.0",
        },
        {
            "name": "express",
            "ecosystem": "npm",
            "resolved_version": "4.18.2",
        },
    ]

    queries = build_osv_queries(dependencies)

    assert len(queries) == 2
    assert queries[0]["package"]["ecosystem"] == "PyPI"
    assert queries[1]["package"]["ecosystem"] == "npm"
    assert queries[0]["version"] == "2.31.0"


@patch("app.services.osv_client.httpx.Client")
def test_query_osv_batch(mock_client):
    response = Mock()
    response.json.return_value = {
        "results": [{"vulns": [{"id": "GHSA-test"}]}, {}]
    }
    response.raise_for_status.return_value = None

    client_instance = mock_client.return_value.__enter__.return_value
    client_instance.post.return_value = response

    dependencies = [
        {
            "name": "requests",
            "ecosystem": "pypi",
            "resolved_version": "2.31.0",
        },
        {
            "name": "express",
            "ecosystem": "npm",
            "resolved_version": "4.18.2",
        },
    ]

    results = query_osv_batch(dependencies)

    assert len(results) == 2
    assert results[0]["vulns"][0]["id"] == "GHSA-test"


@patch("app.services.osv_client.httpx.get")
def test_fetch_osv_advisory(mock_get):
    response = Mock()
    response.json.return_value = {"id": "GHSA-test"}
    response.raise_for_status.return_value = None
    mock_get.return_value = response

    advisory = fetch_osv_advisory("GHSA-test")

    assert advisory["id"] == "GHSA-test"


def test_fetch_osv_advisory_uses_cache():
    advisory_id = "GHSA-cache-test"

    osv_client._advisory_cache.clear()
    clear_persistent_test_cache(advisory_id)

    try:
        with patch("app.services.osv_client.httpx.get") as mock_get:
            response = Mock()
            response.json.return_value = {"id": advisory_id}
            response.raise_for_status.return_value = None
            mock_get.return_value = response

            first = fetch_osv_advisory(advisory_id)
            second = fetch_osv_advisory(advisory_id)

            assert first == second
            assert mock_get.call_count == 1

    finally:
        osv_client._advisory_cache.clear()
        clear_persistent_test_cache(advisory_id)
def test_fetch_osv_advisory_refreshes_expired_cache():
    advisory_id = "GHSA-expired-test"

    osv_client._advisory_cache.clear()
    clear_persistent_test_cache(advisory_id)

    try:
        with patch("app.services.osv_client.httpx.get") as mock_get:
            response = Mock()
            response.json.return_value = {"id": advisory_id}
            response.raise_for_status.return_value = None
            mock_get.return_value = response

            fetch_osv_advisory(advisory_id)

            # Expire the in-memory entry
            osv_client._advisory_cache[advisory_id] = (
                0,
                {"id": advisory_id},
            )

            # Remove the persistent entry to simulate a cache miss
            clear_persistent_test_cache(advisory_id)

            fetch_osv_advisory(advisory_id)

            assert mock_get.call_count == 2

    finally:
        osv_client._advisory_cache.clear()
        clear_persistent_test_cache(advisory_id)

def test_fetch_osv_advisory_evicts_oldest_entry():
    osv_client._advisory_cache.clear()
    original_limit = osv_client.CACHE_MAX_ENTRIES

    try:
        osv_client.CACHE_MAX_ENTRIES = 2

        with patch("app.services.osv_client.httpx.get") as mock_get:
            response = Mock()
            response.raise_for_status.return_value = None
            mock_get.side_effect = [
                Mock(json=lambda: {"id": "GHSA-one"}),
                Mock(json=lambda: {"id": "GHSA-two"}),
                Mock(json=lambda: {"id": "GHSA-three"}),
            ]

            fetch_osv_advisory("GHSA-one")
            fetch_osv_advisory("GHSA-two")
            fetch_osv_advisory("GHSA-three")

            assert len(osv_client._advisory_cache) == 2
            assert "GHSA-one" not in osv_client._advisory_cache
            assert "GHSA-two" in osv_client._advisory_cache
            assert "GHSA-three" in osv_client._advisory_cache

    finally:
        osv_client.CACHE_MAX_ENTRIES = original_limit
        osv_client._advisory_cache.clear()
