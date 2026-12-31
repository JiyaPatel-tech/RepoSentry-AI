
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services.dependency_persistence_service import (
    save_repository_dependencies,
)


def sample_dependency():
    return {
        "name": "requests",
        "ecosystem": "pypi",
        "version_constraint": ">=2.30",
        "resolved_version": None,
        "manifest_path": "requirements.txt",
        "dependency_type": "direct",
    }


def test_inserts_new_dependency():
    db = MagicMock()
    db.scalar.return_value = None

    result = save_repository_dependencies(
        db=db,
        repository_id=5,
        dependencies=[sample_dependency()],
    )

    assert result["dependencies_found"] == 1
    assert result["dependencies_inserted"] == 1
    assert result["dependencies_updated"] == 0
    db.add.assert_called_once()
    db.flush.assert_called_once()


def test_updates_existing_dependency():
    db = MagicMock()

    existing = SimpleNamespace(
        version_constraint=">=2.0",
        resolved_version="2.30.0",
        dependency_type="direct",
    )
    db.scalar.return_value = existing

    dependency = sample_dependency()
    dependency["version_constraint"] = ">=2.30"

    result = save_repository_dependencies(
        db=db,
        repository_id=5,
        dependencies=[dependency],
    )

    assert result["dependencies_inserted"] == 0
    assert result["dependencies_updated"] == 1
    assert existing.version_constraint == ">=2.30"
    db.add.assert_not_called()
    db.flush.assert_called_once()


def test_empty_dependency_list():
    db = MagicMock()

    result = save_repository_dependencies(
        db=db,
        repository_id=5,
        dependencies=[],
    )

    assert result == {
        "dependencies_found": 0,
        "dependencies_inserted": 0,
        "dependencies_updated": 0,
    }
    db.add.assert_not_called()
    db.flush.assert_called_once()


def test_failure_rolls_back_transaction():
    db = MagicMock()
    db.scalar.side_effect = RuntimeError("Database failure")

    try:
        save_repository_dependencies(
            db=db,
            repository_id=5,
            dependencies=[sample_dependency()],
        )
        assert False, "Expected database error"
    except RuntimeError:
        pass

    db.rollback.assert_called_once()
