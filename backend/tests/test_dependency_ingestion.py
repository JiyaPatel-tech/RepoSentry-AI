
import json

import pytest

from app.services.dependency_ingestion_service import (
    discover_manifests,
    parse_dependency_manifests,
)


def test_parses_requirements_txt(tmp_path):
    (tmp_path / "requirements.txt").write_text(
        "fastapi==0.143.0\n"
        "requests>=2.30.0\n"
        "# comment\n",
        encoding="utf-8",
    )

    results = parse_dependency_manifests(str(tmp_path))

    assert len(results) == 2
    assert results[0]["name"] == "fastapi"
    assert results[0]["version_constraint"] == "==0.143.0"
    assert results[0]["ecosystem"] == "pypi"


def test_parses_pyproject_toml(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        """
[project]
dependencies = [
    "fastapi>=0.100",
    "requests==2.31.0"
]

[project.optional-dependencies]
dev = ["pytest>=8.0"]
""",
        encoding="utf-8",
    )

    results = parse_dependency_manifests(str(tmp_path))

    assert len(results) == 3
    assert results[0]["name"] == "fastapi"
    assert results[2]["dependency_type"] == "optional:dev"


def test_parses_package_json(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps({
            "dependencies": {
                "react": "^19.0.0"
            },
            "devDependencies": {
                "vite": "^8.0.0"
            }
        }),
        encoding="utf-8",
    )

    results = parse_dependency_manifests(str(tmp_path))

    assert len(results) == 2
    assert results[0]["name"] == "react"
    assert results[0]["ecosystem"] == "npm"
    assert results[1]["dependency_type"] == "development"


def test_parses_package_lock(tmp_path):
    (tmp_path / "package-lock.json").write_text(
        json.dumps({
            "lockfileVersion": 3,
            "packages": {
                "": {"name": "demo", "version": "1.0.0"},
                "node_modules/react": {"version": "19.0.0"},
                "node_modules/vite": {
                    "version": "8.0.0",
                    "dev": True
                }
            }
        }),
        encoding="utf-8",
    )

    results = parse_dependency_manifests(str(tmp_path))

    assert len(results) == 2
    assert results[0]["name"] == "react"
    assert results[0]["resolved_version"] == "19.0.0"


def test_ignores_node_modules_and_git(tmp_path):
    (tmp_path / "requirements.txt").write_text(
        "fastapi==0.143.0\n",
        encoding="utf-8",
    )

    ignored = tmp_path / "node_modules" / "example"
    ignored.mkdir(parents=True)
    (ignored / "package.json").write_text("{}")

    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "package.json").write_text("{}")

    manifests = discover_manifests(str(tmp_path))

    assert len(manifests) == 1
    assert manifests[0].name == "requirements.txt"


def test_returns_empty_list_when_no_manifests(tmp_path):
    results = parse_dependency_manifests(str(tmp_path))

    assert results == []


def test_rejects_nonexistent_repository(tmp_path):
    missing = tmp_path / "missing"

    with pytest.raises(ValueError, match="does not exist"):
        parse_dependency_manifests(str(missing))


def test_parses_poetry_lock(tmp_path):
    (tmp_path / "poetry.lock").write_text(
        """
[[package]]
name = "requests"
version = "2.31.0"

[[package]]
name = "urllib3"
version = "2.0.7"
""",
        encoding="utf-8",
    )

    results = parse_dependency_manifests(str(tmp_path))

    assert len(results) == 2
    assert results[0]["name"] == "requests"
    assert results[0]["resolved_version"] == "2.31.0"
    assert results[0]["ecosystem"] == "pypi"
    assert results[0]["dependency_type"] == "locked"


def test_parses_uv_lock(tmp_path):
    (tmp_path / "uv.lock").write_text(
        """
version = 1
revision = 3

[[package]]
name = "requests"
version = "2.32.3"

[[package]]
name = "urllib3"
version = "2.2.2"
""",
        encoding="utf-8",
    )

    results = parse_dependency_manifests(str(tmp_path))

    assert len(results) == 2
    assert results[0]["name"] == "requests"
    assert results[0]["resolved_version"] == "2.32.3"
    assert results[0]["ecosystem"] == "pypi"
    assert results[0]["dependency_type"] == "locked"
