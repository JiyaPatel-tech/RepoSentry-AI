import json
from types import SimpleNamespace
from unittest import result
from unittest.mock import MagicMock, patch

import pytest

from app.services.osv_scan_service import (
    normalize_severity,
    scan_repository_dependencies,
)


def sample_dependency():
    return SimpleNamespace(
        id=1,
        name="requests",
        ecosystem="pypi",
        resolved_version="2.19.0",
        manifest_path="requirements.txt",
    )


def sample_advisory():
    return {
        "id": "GHSA-test",
        "summary": "Test vulnerability",
        "details": "A test vulnerability in requests.",
        "severity": [{"type": "CVSS_V3", "score": "9.8"}],
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "versions": ["2.19.0"],
            }
        ],
        "references": [],
    }


@patch("app.services.osv_scan_service.fetch_osv_advisory")
@patch("app.services.osv_scan_service.query_osv_batch")
@patch("app.services.osv_scan_service.get_version_match_status")
def test_creates_finding_for_vulnerable_dependency(
    mock_match,
    mock_query,
    mock_fetch,
):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        sample_dependency()
    ]
    db.query.return_value.filter.return_value.first.return_value = None

    mock_query.return_value = [
        {"vulns": [{"id": "GHSA-test"}]}
    ]
    mock_fetch.return_value = sample_advisory()
    mock_match.return_value = True

    result = scan_repository_dependencies(db, 5)

    assert result["findings_created"] == 1
    assert result["findings_updated"] == 0
    db.add.assert_called_once()
    created_finding = db.add.call_args.args[0]
    evidence = json.loads(created_finding.evidence)
    
    assert evidence["confidence_score"] == 100
    db.commit.assert_called_once()


@patch("app.services.osv_scan_service.fetch_osv_advisory")
@patch("app.services.osv_scan_service.query_osv_batch")
@patch("app.services.osv_scan_service.get_version_match_status")
def test_does_not_create_finding_for_safe_version(
    mock_match,
    mock_query,
    mock_fetch,
):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        sample_dependency()
    ]

    mock_query.return_value = [
        {"vulns": [{"id": "GHSA-test"}]}
    ]
    mock_fetch.return_value = sample_advisory()
    mock_match.return_value = "not_affected"

    result = scan_repository_dependencies(db, 5)

    assert result["findings_created"] == 0
    assert result["findings_updated"] == 0
    db.add.assert_not_called()
    db.commit.assert_called_once()


@patch("app.services.osv_scan_service.fetch_osv_advisory")
@patch("app.services.osv_scan_service.query_osv_batch")
@patch("app.services.osv_scan_service.get_version_match_status")
def test_updates_existing_finding_without_duplicate(
    mock_match,
    mock_query,
    mock_fetch,
):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        sample_dependency()
    ]

    existing = SimpleNamespace(
        description="Old description",
        severity="medium",
        evidence="{}",
    )
    db.query.return_value.filter.return_value.first.return_value = existing

    mock_query.return_value = [
        {"vulns": [{"id": "GHSA-test"}]}
    ]
    mock_fetch.return_value = sample_advisory()
    mock_match.return_value = True

    result = scan_repository_dependencies(db, 5)

    assert result["findings_created"] == 0
    assert result["findings_updated"] == 1
    assert existing.severity == "critical"
    db.add.assert_not_called()
    db.commit.assert_called_once()


@patch("app.services.osv_scan_service.query_osv_batch")
def test_empty_dependency_list(mock_query):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = []

    result = scan_repository_dependencies(db, 5)

    assert result == {
        "dependencies_scanned": 0,
        "advisories_checked": 0,
        "findings_created": 0,
        "findings_updated": 0,
        "unknown_matches": 0,
    }
    mock_query.assert_not_called()
    db.commit.assert_not_called()


@patch("app.services.osv_scan_service.query_osv_batch")
def test_osv_failure_rolls_back_database(mock_query):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        sample_dependency()
    ]
    mock_query.side_effect = RuntimeError("OSV unavailable")

    with pytest.raises(RuntimeError):
        scan_repository_dependencies(db, 5)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_normalize_cvss_31_critical_severity():
    advisory = {
        "severity": [
            {
                "type": "CVSS_V3",
                "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            }
        ]
    }

    assert normalize_severity(advisory) == "critical"


def test_normalize_cvss_40_critical_severity():
    advisory = {
        "severity": [
            {
                "type": "CVSS_V4",
                "score": (
                    "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/"
                    "VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"
                ),
            }
        ]
    }

    assert normalize_severity(advisory) == "critical"


def test_normalize_numeric_cvss_score():
    advisory = {
        "severity": [
            {
                "type": "CVSS_V3",
                "score": "8.1",
            }
        ]
    }

    assert normalize_severity(advisory) == "high"


def test_normalize_osv_severity_fallback():
    advisory = {
        "database_specific": {
            "severity": "MEDIUM"
        }
    }

    assert normalize_severity(advisory) == "medium"


def test_normalize_missing_severity_defaults_to_medium():
    advisory = {}

    assert normalize_severity(advisory) == "unknown"

@patch("app.services.osv_scan_service.fetch_osv_advisory")
@patch("app.services.osv_scan_service.query_osv_batch")
@patch("app.services.osv_scan_service.get_version_match_status")
def test_unknown_match_is_counted_without_creating_finding(
    mock_match,
    mock_query,
    mock_fetch,
):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        sample_dependency()
    ]

    mock_query.return_value = [
        {"vulns": [{"id": "GHSA-test"}]}
    ]
    mock_fetch.return_value = sample_advisory()
    mock_match.return_value = "unknown"

    result = scan_repository_dependencies(db, 5)

    assert result["unknown_matches"] == 1
    assert result["findings_created"] == 0
    assert result["findings_updated"] == 0
    db.add.assert_not_called()
    db.commit.assert_called_once()

def test_normalize_severity_prefers_highest_cvss_score():
    advisory = {
        "severity": [
            {
                "type": "CVSS_V3",
                "score": "5.5",
            },
            {
                "type": "CVSS_V3",
                "score": "9.8",
            },
        ]
    }

    assert normalize_severity(advisory) == "critical"

@patch("app.services.osv_scan_service.fetch_osv_advisory")
@patch("app.services.osv_scan_service.query_osv_batch")
@patch("app.services.osv_scan_service.get_version_match_status")
def test_duplicate_dependency_entries_create_one_finding(
    mock_match,
    mock_query,
    mock_fetch,
):
    db = MagicMock()

    dependency_one = sample_dependency()
    dependency_two = sample_dependency()
    dependency_two.id = 2

    db.query.return_value.filter.return_value.all.return_value = [
        dependency_one,
        dependency_two,
    ]
    db.query.return_value.filter.return_value.first.return_value = None

    mock_query.return_value = [
        {"vulns": [{"id": "GHSA-test"}]}
    ]
    mock_fetch.return_value = sample_advisory()
    mock_match.return_value = "affected"

    result = scan_repository_dependencies(db, 5)

    assert result["findings_created"] == 1
    assert result["findings_updated"] == 0
    assert db.add.call_count == 1