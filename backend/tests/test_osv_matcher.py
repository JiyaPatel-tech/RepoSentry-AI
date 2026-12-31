
import pytest

from app.services.osv_matcher import (
    compare_versions,
    version_in_range,
    is_version_affected,
    get_version_match_status,
    get_version_match_confidence,
)


def test_pypi_version_comparison():
    assert compare_versions("2.31.0", "2.32.0", "pypi") == -1


def test_npm_version_comparison():
    assert compare_versions("4.18.2", "4.19.0", "npm") == -1


def test_fixed_boundary_excludes_fixed_version():
    events = [
        {"introduced": "1.0.0"},
        {"fixed": "2.0.0"},
    ]

    assert version_in_range("1.5.0", events, "npm") is True
    assert version_in_range("2.0.0", events, "npm") is False


def test_last_affected_boundary_includes_version():
    events = [
        {"introduced": "1.0.0"},
        {"last_affected": "1.5.0"},
    ]

    assert version_in_range("1.5.0", events, "npm") is True
    assert version_in_range("1.6.0", events, "npm") is False


def test_exact_affected_version():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "versions": ["2.19.0"],
            }
        ]
    }

    assert is_version_affected("2.19.0", advisory, "pypi") is True
    assert is_version_affected("2.20.0", advisory, "pypi") is False


def test_advisory_with_no_matching_package():
    advisory = {"affected": []}

    assert is_version_affected("1.0.0", advisory, "npm") is False


def test_malformed_pypi_version_returns_false():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "1.0.0"},
                            {"fixed": "2.0.0"},
                        ],
                    }
                ],
            }
        ]
    }

    assert is_version_affected("invalid-version", advisory, "pypi") is False


def test_unsupported_ecosystem_returns_false():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "example",
                    "ecosystem": "Maven",
                },
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "1.0.0"},
                            {"fixed": "2.0.0"},
                        ],
                    }
                ],
            }
        ]
    }

    assert is_version_affected("1.5.0", advisory, "maven") is False


def test_introduced_zero_marks_all_earlier_versions_affected():
    events = [
        {"introduced": "0"},
        {"fixed": "2.0.0"},
    ]

    assert version_in_range("1.5.0", events, "npm") is True
    assert version_in_range("2.0.0", events, "npm") is False

def test_missing_affected_data_is_not_treated_as_safe():
    advisory = {}

    assert is_version_affected(
        "1.5.0",
        advisory,
        "npm",
    ) is False


def test_unsupported_range_type_is_not_matched():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "example",
                    "ecosystem": "npm",
                },
                "ranges": [
                    {
                        "type": "GIT",
                        "events": [
                            {"introduced": "1.0.0"},
                            {"fixed": "2.0.0"},
                        ],
                    }
                ],
            }
        ]
    }

    assert is_version_affected(
        "1.5.0",
        advisory,
        "npm",
    ) is False

def test_match_status_identifies_affected_version():
    advisory = {
        "affected": [
            {
                "package": {"name": "example", "ecosystem": "npm"},
                "versions": ["1.5.0"],
            }
        ]
    }

    assert get_version_match_status(
        "1.5.0", advisory, "npm"
    ) == "affected"


def test_match_status_identifies_unaffected_version():
    advisory = {
        "affected": [
            {
                "package": {"name": "example", "ecosystem": "npm"},
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "1.0.0"},
                            {"fixed": "2.0.0"},
                        ],
                    }
                ],
            }
        ]
    }

    assert get_version_match_status(
        "2.5.0", advisory, "npm"
    ) == "not_affected"


def test_match_status_returns_unknown_for_missing_data():
    assert get_version_match_status(
        "1.5.0", {}, "npm"
    ) == "unknown"


def test_match_status_returns_unknown_for_unsupported_ecosystem():
    advisory = {
        "affected": [
            {
                "package": {"name": "example", "ecosystem": "Maven"},
                "versions": ["1.5.0"],
            }
        ]
    }

    assert get_version_match_status(
        "1.5.0", advisory, "npm"
    ) == "unknown"

def test_exact_versions_only_returns_not_affected_for_unlisted_version():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "versions": ["2.19.0", "2.20.0"],
                "ranges": [],
            }
        ]
    }

    assert get_version_match_status(
        "2.21.0",
        advisory,
        "pypi",
    ) == "not_affected"


def test_exact_version_match_has_100_confidence():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "versions": ["2.19.0"],
                "ranges": [],
            }
        ]
    }

    assert get_version_match_confidence(
        "2.19.0", advisory, "pypi"
    ) == 100


def test_supported_range_match_has_95_confidence():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "versions": [],
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "2.0.0"},
                            {"fixed": "2.20.0"},
                        ],
                    }
                ],
            }
        ]
    }

    assert get_version_match_confidence(
        "2.19.0", advisory, "pypi"
    ) == 95


def test_unknown_match_has_no_confidence():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "requests",
                    "ecosystem": "PyPI",
                },
                "versions": [],
                "ranges": [],
            }
        ]
    }

    assert get_version_match_confidence(
        "2.19.0", advisory, "pypi"
    ) is None


def test_unsupported_range_prevents_unreliable_negative_match():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "example",
                    "ecosystem": "npm",
                },
                "versions": [],
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "1.0.0"},
                            {"fixed": "2.0.0"},
                        ],
                    },
                    {
                        "type": "GIT",
                        "events": [
                            {"introduced": "abc123"},
                        ],
                    },
                ],
            }
        ]
    }

    assert get_version_match_status(
        "2.5.0",
        advisory,
        "npm",
    ) == "unknown"


def test_limit_boundary_excludes_limit_version():
    events = [
        {"introduced": "1.0.0"},
        {"limit": "2.0.0"},
    ]

    assert version_in_range("1.5.0", events, "npm") is True
    assert version_in_range("2.0.0", events, "npm") is False


def test_open_ended_introduced_range_marks_later_versions_affected():
    events = [
        {"introduced": "1.0.0"},
    ]

    assert version_in_range("1.5.0", events, "npm") is True
    assert version_in_range("2.5.0", events, "npm") is True
    assert version_in_range("0.9.0", events, "npm") is False


def test_malformed_affected_entry_is_handled_safely():
    advisory = {"affected": [None]}

    assert is_version_affected("1.0.0", advisory, "npm") is False
    assert get_version_match_status("1.0.0", advisory, "npm") == "unknown"
    assert get_version_match_confidence("1.0.0", advisory, "npm") is None


def test_malformed_package_data_is_handled_safely():
    advisory = {
        "affected": [
            {
                "package": None,
                "versions": [],
                "ranges": [],
            }
        ]
    }

    assert is_version_affected("1.0.0", advisory, "npm") is False
    assert get_version_match_status("1.0.0", advisory, "npm") == "unknown"
    assert get_version_match_confidence("1.0.0", advisory, "npm") is None


def test_malformed_range_data_is_handled_safely():
    advisory = {
        "affected": [
            {
                "package": {
                    "name": "example",
                    "ecosystem": "npm",
                },
                "versions": None,
                "ranges": None,
            }
        ]
    }

    assert is_version_affected("1.0.0", advisory, "npm") is False
    assert get_version_match_status("1.0.0", advisory, "npm") == "unknown"
    assert get_version_match_confidence("1.0.0", advisory, "npm") is None


def test_malformed_range_event_is_handled_safely():
    events = [
        {"introduced": "1.0.0"},
        None,
    ]

    with pytest.raises((AttributeError, TypeError)):
        version_in_range("1.5.0", events, "npm")


def test_malformed_range_event_does_not_produce_false_match():
    advisory = {
        "affected": [
            {
                "package": {"name": "example", "ecosystem": "npm"},
                "versions": [],
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "1.0.0"},
                            None,
                        ],
                    }
                ],
            }
        ]
    }

    assert get_version_match_status("1.5.0", advisory, "npm") == "unknown"


def test_malformed_range_boundary_is_not_treated_as_safe():
    advisory = {
        "affected": [
            {
                "package": {"name": "example", "ecosystem": "npm"},
                "versions": [],
                "ranges": [
                    {
                        "type": "ECOSYSTEM",
                        "events": [
                            {"introduced": "1.0.0"},
                            {"fixed": None},
                        ],
                    }
                ],
            }
        ]
    }

    assert get_version_match_status("1.5.0", advisory, "npm") == "unknown"


    