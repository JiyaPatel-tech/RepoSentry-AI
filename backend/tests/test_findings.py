from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from tests.test_repositories import register_and_login
from tests.test_investigations import create_repository


def create_finding(client, user, repository_id):
    # Create a finding through the test database session.
    # The API currently exposes read and status-update routes only.
    from app.database import SessionLocal
    from app.reposentry_models import SecurityFinding

    db = SessionLocal()
    try:
        finding = SecurityFinding(
            repository_id=repository_id,
            title=f"Test finding {uuid4().hex[:8]}",
            description="A test security finding.",
            severity="medium",
            category="injection",
            file_path="app/example.py",
            start_line=10,
            end_line=12,
            evidence='{"source": "OSV", "confidence_score": 95}',
            status="open",
        )
        db.add(finding)
        db.commit()
        db.refresh(finding)
        return finding.id
    finally:
        db.close()


def test_findings_require_authentication():
    with TestClient(app) as client:
        response = client.get("/findings")

    assert response.status_code == 401, response.text


def test_user_can_list_and_update_own_finding():
    with TestClient(app) as client:
        user = register_and_login(client)
        repository = create_repository(client, user)
        finding_id = create_finding(client, user, repository["id"])

        list_response = client.get(
            "/findings",
            headers=user["headers"],
        )
        assert list_response.status_code == 200, list_response.text
        listed_finding = next(
            item for item in list_response.json() if item["id"] == finding_id
        )
        assert listed_finding["confidence_score"] == 95

        detail_response = client.get(
            f"/findings/{finding_id}",
            headers=user["headers"],
        )
        assert detail_response.status_code == 200, detail_response.text
        assert detail_response.json()["confidence_score"] == 95

        update_response = client.patch(
            f"/findings/{finding_id}/status",
            json={"status": "resolved"},
            headers=user["headers"],
        )
        assert update_response.status_code == 200, update_response.text
        assert update_response.json()["status"] == "resolved"


def test_user_cannot_view_another_users_finding():
    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)
        repository = create_repository(client, owner)
        finding_id = create_finding(client, owner, repository["id"])

        response = client.get(
            f"/findings/{finding_id}",
            headers=other_user["headers"],
        )

        assert response.status_code == 404, response.text
