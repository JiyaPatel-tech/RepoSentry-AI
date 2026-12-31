
from uuid import uuid4

from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.main import app


def register_and_login(client):
    email = f"repo_user_{uuid4().hex[:10]}@example.com"
    password = "TestPassword123!"

    register_response = client.post(
        "/auth/register",
        json={
            "full_name": "Repository Tester",
            "email": email,
            "password": password,
        },
    )

    assert register_response.status_code in (200, 201), (
        register_response.text
    )

    login_response = client.post(
        "/auth/login",
        data={
            "username": email,
            "password": password,
        },
    )

    assert login_response.status_code == 200, login_response.text

    token = login_response.json()["access_token"]

    return {
        "email": email,
        "headers": {"Authorization": f"Bearer {token}"},
    }


def test_repository_list_requires_authentication():
    with TestClient(app) as client:
        response = client.get("/repositories")

    assert response.status_code == 401, response.text


def test_user_can_create_and_list_repository():
    with TestClient(app) as client:
        user = register_and_login(client)

        payload = {
            "name": f"Demo-{uuid4().hex[:8]}",
            "provider": "github",
            "remote_url": "https://github.com/example/demo",
            "default_branch": "main",
            "description": "Automated API test",
        }

        create_response = client.post(
            "/repositories",
            json=payload,
            headers=user["headers"],
        )

        assert create_response.status_code == 201, create_response.text

        created = create_response.json()
        assert created["name"] == payload["name"]
        assert created["owner_id"] is not None

        list_response = client.get(
            "/repositories",
            headers=user["headers"],
        )

        assert list_response.status_code == 200, list_response.text

        repository_ids = {
            repository["id"] for repository in list_response.json()
        }
        assert created["id"] in repository_ids


def test_user_cannot_access_another_users_repository():
    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Private-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/private-demo",
                "default_branch": "main",
                "description": "Private ownership test",
            },
            headers=owner["headers"],
        )

        assert create_response.status_code == 201, create_response.text
        repository_id = create_response.json()["id"]

        # The other user must not see the owner's repository in their list.
        list_response = client.get(
            "/repositories",
            headers=other_user["headers"],
        )

        assert list_response.status_code == 200, list_response.text
        visible_ids = {
            repository["id"] for repository in list_response.json()
        }
        assert repository_id not in visible_ids

        # Direct access must also be blocked.
        detail_response = client.get(
            f"/repositories/{repository_id}",
            headers=other_user["headers"],
        )

        assert detail_response.status_code == 404, detail_response.text


def test_dependency_ingestion_endpoint(monkeypatch, tmp_path):
    from app.routers import repositories as repository_router

    with TestClient(app) as client:
        user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Dependency-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/demo",
                "default_branch": "main",
                "description": "Dependency API test",
            },
            headers=user["headers"],
        )
        assert create_response.status_code == 201

        repository_id = create_response.json()["id"]

        repository_path = tmp_path / str(repository_id)
        repository_path.mkdir()

        monkeypatch.setattr(
            repository_router,
            "STORAGE_ROOT",
            tmp_path,
        )
        monkeypatch.setattr(
            repository_router,
            "parse_dependency_manifests",
            lambda path: [
                {
                    "name": "requests",
                    "ecosystem": "pypi",
                    "version_constraint": ">=2.30",
                    "resolved_version": None,
                    "manifest_path": "requirements.txt",
                    "dependency_type": "direct",
                }
            ],
        )
        monkeypatch.setattr(
            repository_router,
            "save_repository_dependencies",
            lambda **kwargs: {
                "dependencies_found": 1,
                "dependencies_inserted": 1,
                "dependencies_updated": 0,
            },
        )

        response = client.post(
            f"/repositories/{repository_id}/dependencies/ingest",
            headers=user["headers"],
        )

        assert response.status_code == 200, response.text
        assert response.json()["dependencies_inserted"] == 1


def test_other_user_cannot_ingest_dependencies():
    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Private-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/private",
                "default_branch": "main",
                "description": "Ownership test",
            },
            headers=owner["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        response = client.post(
            f"/repositories/{repository_id}/dependencies/ingest",
            headers=other_user["headers"],
        )

        assert response.status_code == 404


def test_dependency_ingestion_requires_cloned_repository(
    monkeypatch,
    tmp_path,
):
    from app.routers import repositories as repository_router

    with TestClient(app) as client:
        user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Missing-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/missing",
                "default_branch": "main",
                "description": "Missing clone test",
            },
            headers=user["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        monkeypatch.setattr(
            repository_router,
            "STORAGE_ROOT",
            tmp_path,
        )

        response = client.post(
            f"/repositories/{repository_id}/dependencies/ingest",
            headers=user["headers"],
        )

        assert response.status_code == 400


def test_owner_can_scan_repository_dependencies(monkeypatch):
    from app.routers import repositories as repository_router

    monkeypatch.setattr(
        repository_router,
        "scan_repository_dependencies",
        lambda db, repository_id: {
            "dependencies_scanned": 7,
            "advisories_checked": 3,
            "findings_created": 2,
            "findings_updated": 0,
        },
    )

    with TestClient(app) as client:
        user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Scan-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/scan",
                "default_branch": "main",
                "description": "OSV scan test",
            },
            headers=user["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        response = client.post(
            f"/repositories/{repository_id}/dependencies/scan",
            headers=user["headers"],
        )

        assert response.status_code == 200, response.text
        assert response.json()["findings_created"] == 2
        assert response.json()["dependencies_scanned"] == 7


def test_other_user_cannot_scan_repository(monkeypatch):
    from app.routers import repositories as repository_router

    scanner = MagicMock()
    monkeypatch.setattr(
        repository_router,
        "scan_repository_dependencies",
        scanner,
    )

    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Private-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/private",
                "default_branch": "main",
                "description": "Private scan test",
            },
            headers=owner["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        response = client.post(
            f"/repositories/{repository_id}/dependencies/scan",
            headers=other_user["headers"],
        )

        assert response.status_code == 404
        scanner.assert_not_called()


def test_scanning_nonexistent_repository():
    with TestClient(app) as client:
        user = register_and_login(client)

        response = client.post(
            "/repositories/999999/dependencies/scan",
            headers=user["headers"],
        )

        assert response.status_code == 404


def test_osv_scan_failure_returns_gateway_error(monkeypatch):
    from app.routers import repositories as repository_router

    def failing_scan(db, repository_id):
        raise RuntimeError("OSV unavailable")

    monkeypatch.setattr(
        repository_router,
        "scan_repository_dependencies",
        failing_scan,
    )

    with TestClient(app) as client:
        user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Failure-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/failure",
                "default_branch": "main",
                "description": "OSV failure test",
            },
            headers=user["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        response = client.post(
            f"/repositories/{repository_id}/dependencies/scan",
            headers=user["headers"],
        )

        assert response.status_code == 502

def test_other_user_cannot_ingest_repository(monkeypatch):
    from app.routers import repositories as repository_router

    clone = MagicMock()
    monkeypatch.setattr(repository_router, "clone_repository", clone)

    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Private-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/private",
                "default_branch": "main",
                "description": "Ownership test",
            },
            headers=owner["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        response = client.post(
            f"/repositories/{repository_id}/ingest",
            headers=other_user["headers"],
        )

        assert response.status_code == 404
        clone.assert_not_called()

def test_other_user_cannot_sync_repository(monkeypatch):
    from app.routers import repositories as repository_router

    sync = MagicMock()
    monkeypatch.setattr(repository_router, "sync_repository", sync)

    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)

        create_response = client.post(
            "/repositories",
            json={
                "name": f"Private-{uuid4().hex[:8]}",
                "provider": "github",
                "remote_url": "https://github.com/example/private",
                "default_branch": "main",
                "description": "Ownership test",
            },
            headers=owner["headers"],
        )

        assert create_response.status_code == 201
        repository_id = create_response.json()["id"]

        response = client.post(
            f"/repositories/{repository_id}/sync",
            headers=other_user["headers"],
        )

        assert response.status_code == 404
        sync.assert_not_called()

