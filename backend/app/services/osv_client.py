
import httpx
import time
from copy import deepcopy
from collections import OrderedDict
from threading import Lock

from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.reposentry_models import OSVAdvisoryCache

CACHE_TTL_SECONDS = 3600
CACHE_MAX_ENTRIES = 500

_advisory_cache = OrderedDict()
_cache_lock = Lock()


OSV_API_URL = "https://api.osv.dev/v1"
REQUEST_TIMEOUT = 15.0
BATCH_SIZE = 100

ECOSYSTEM_MAP = {
    "pypi": "PyPI",
    "npm": "npm",
}


def build_osv_queries(dependencies: list[dict]) -> list[dict]:
    """Convert repository dependencies into OSV query objects."""
    queries = []
    seen = set()

    for dependency in dependencies:
        ecosystem = ECOSYSTEM_MAP.get(
            dependency["ecosystem"].lower()
        )

        if not ecosystem:
            continue

        name = dependency["name"].strip()

        if not name:
            continue

        version = dependency.get("resolved_version")

        key = (ecosystem, name.lower(), version)

        if key in seen:
            continue

        seen.add(key)

        query = {
            "package": {
                "name": name,
                "ecosystem": ecosystem,
            }
        }

        if version:
            query["version"] = version

        queries.append(query)

    return queries


def query_osv_batch(
    dependencies: list[dict],
    timeout: float = REQUEST_TIMEOUT,
) -> list[dict]:
    """Query OSV.dev for vulnerabilities affecting dependencies."""
    queries = build_osv_queries(dependencies)

    if not queries:
        return []

    results = []

    with httpx.Client(timeout=timeout) as client:
        for start in range(0, len(queries), BATCH_SIZE):
            batch = queries[start:start + BATCH_SIZE]

            response = client.post(
                f"{OSV_API_URL}/querybatch",
                json={"queries": batch},
            )

            response.raise_for_status()

            payload = response.json()
            batch_results = payload.get("results")

            if not isinstance(batch_results, list):
                raise ValueError("Invalid response from OSV API.")

            if len(batch_results) != len(batch):
                raise ValueError(
                    "OSV response count does not match query count."
                )

            results.extend(batch_results)

    return results




def fetch_osv_advisory(
    vulnerability_id: str,
    timeout: float = REQUEST_TIMEOUT,
) -> dict:
    """Retrieve advisory details using in-memory and PostgreSQL TTL caches."""

    if not vulnerability_id or len(vulnerability_id) > 200:
        raise ValueError("Invalid vulnerability ID.")

    now = datetime.now(timezone.utc)
    monotonic_now = time.monotonic()

    # 1. Check in-memory cache
    with _cache_lock:
        cached = _advisory_cache.get(vulnerability_id)

        if cached:
            expires_at, advisory = cached

            if monotonic_now < expires_at:
                _advisory_cache.move_to_end(vulnerability_id)
                return deepcopy(advisory)

            del _advisory_cache[vulnerability_id]

    # 2. Check PostgreSQL cache
    db = SessionLocal()

    try:
        cached_record = (
            db.query(OSVAdvisoryCache)
            .filter(
                OSVAdvisoryCache.advisory_id == vulnerability_id,
                OSVAdvisoryCache.expires_at > now,
            )
            .first()
        )

        if cached_record:
            advisory = deepcopy(cached_record.advisory_data)
            remaining_seconds = max(
                0,
                (cached_record.expires_at - now).total_seconds(),
            )

            with _cache_lock:
                _advisory_cache[vulnerability_id] = (
                    time.monotonic() + remaining_seconds,
                    deepcopy(advisory),
                )
                _advisory_cache.move_to_end(vulnerability_id)

                while len(_advisory_cache) > CACHE_MAX_ENTRIES:
                    _advisory_cache.popitem(last=False)

            return advisory

    except Exception:
        db.rollback()

    finally:
        db.close()

    # 3. Cache miss: fetch from OSV
    response = httpx.get(
        f"{OSV_API_URL}/vulns/{vulnerability_id}",
        timeout=timeout,
    )

    response.raise_for_status()

    advisory = response.json()

    if advisory.get("id") != vulnerability_id:
        raise ValueError("OSV advisory ID mismatch.")

    # 4. Save in in-memory cache
    with _cache_lock:
        _advisory_cache[vulnerability_id] = (
            time.monotonic() + CACHE_TTL_SECONDS,
            deepcopy(advisory),
        )

        _advisory_cache.move_to_end(vulnerability_id)

        while len(_advisory_cache) > CACHE_MAX_ENTRIES:
            _advisory_cache.popitem(last=False)

    # 5. Save in PostgreSQL cache
    db = SessionLocal()

    try:
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=CACHE_TTL_SECONDS
        )

        cached_record = (
            db.query(OSVAdvisoryCache)
            .filter(
                OSVAdvisoryCache.advisory_id == vulnerability_id
            )
            .first()
        )

        if cached_record:
            cached_record.advisory_data = deepcopy(advisory)
            cached_record.fetched_at = datetime.now(timezone.utc)
            cached_record.expires_at = expires_at
        else:
            db.add(
                OSVAdvisoryCache(
                    advisory_id=vulnerability_id,
                    advisory_data=deepcopy(advisory),
                    fetched_at=datetime.now(timezone.utc),
                    expires_at=expires_at,
                )
            )

        db.commit()

    except Exception:
        db.rollback()

    finally:
        db.close()

    return advisory
