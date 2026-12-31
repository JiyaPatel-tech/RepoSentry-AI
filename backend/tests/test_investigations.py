
import pytest
from uuid import uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.reposentry_models import Investigation
from app.main import app
from tests.test_repositories import register_and_login


def create_repository(client, user):
    payload = {
        "name": f"Investigation-{uuid4().hex[:8]}",
        "provider": "github",
        "remote_url": "https://github.com/example/demo",
        "default_branch": "main",
        "description": "Investigation API test",
    }

    response = client.post(
        "/repositories",
        json=payload,
        headers=user["headers"],
    )

    assert response.status_code == 201, response.text
    return response.json()


def reset_investigation_to_pending(investigation_id):
    db = SessionLocal()

    try:
        investigation = db.get(Investigation, investigation_id)

        assert investigation is not None, "Investigation not found"

        investigation.status = "pending"
        investigation.answer = None

        db.commit()

    finally:
        db.close()


def test_investigation_list_requires_authentication():
    with TestClient(app) as client:
        response = client.get("/investigations")

    assert response.status_code == 401, response.text


def test_user_can_create_and_list_investigation():
    with TestClient(app) as client:
        user = register_and_login(client)
        repository = create_repository(client, user)

        payload = {
            "repository_id": repository["id"],
            "question": "Why does authentication fail for valid users?",
        }

        create_response = client.post(
            "/investigations",
            json=payload,
            headers=user["headers"],
        )

        assert create_response.status_code == 201, create_response.text

        investigation = create_response.json()

        expected_claim_result = {
            "status": "passed",
            "total_claims": 2,
            "supported_count": 2,
            "unsupported_count": 0,
            "uncertain_count": 0,
            "claims": [
                {
                    "claim": "Authentication checks user activity.",
                    "citation_ids": ["E1"],
                    "verdict": "supported",
                    "reason": "Confirmed by supplied code evidence.",
                },
                {
                    "claim": "Invalid users are rejected.",
                    "citation_ids": ["E2"],
                    "verdict": "supported",
                    "reason": "Confirmed by supplied code evidence.",
                },
            ],
            "issues": [],
        }

        # Verify claim-verification result in POST response.
        assert (
            investigation["claim_verification_result"]
            == expected_claim_result
        )

        assert investigation["repository_id"] == repository["id"]
        assert investigation["question"] == payload["question"]
        assert investigation["requested_by"] is not None
        assert investigation["status"] == "completed"
        assert investigation["answer"] is not None
        assert len(investigation["answer"]) > 0

        # Verify investigation appears in the list.
        list_response = client.get(
            "/investigations",
            headers=user["headers"],
        )

        assert list_response.status_code == 200, list_response.text

        investigation_ids = {
            item["id"] for item in list_response.json()
        }

        assert investigation["id"] in investigation_ids

        # Verify investigation detail and persisted claim result.
        detail_response = client.get(
            f"/investigations/{investigation['id']}",
            headers=user["headers"],
        )

        assert detail_response.status_code == 200, detail_response.text
        assert detail_response.json()["id"] == investigation["id"]

        assert (
            detail_response.json()["claim_verification_result"]
            == expected_claim_result
        )


def test_user_cannot_investigate_another_users_repository():
    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)
        repository = create_repository(client, owner)

        response = client.post(
            "/investigations",
            json={
                "repository_id": repository["id"],
                "question": "Inspect this repository for security issues",
            },
            headers=other_user["headers"],
        )

        assert response.status_code == 404, response.text


def test_user_cannot_view_another_users_investigation():
    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)
        repository = create_repository(client, owner)

        create_response = client.post(
            "/investigations",
            json={
                "repository_id": repository["id"],
                "question": "Investigate a possible SQL injection issue",
            },
            headers=owner["headers"],
        )

        assert create_response.status_code == 201, create_response.text

        investigation_id = create_response.json()["id"]
        reset_investigation_to_pending(investigation_id)

        response = client.get(
            f"/investigations/{investigation_id}",
            headers=other_user["headers"],
        )

        assert response.status_code == 404, response.text


def test_investigation_status_transitions():
    with TestClient(app) as client:
        user = register_and_login(client)
        repository = create_repository(client, user)

        create_response = client.post(
            "/investigations",
            json={
                "repository_id": repository["id"],
                "question": "Investigate a possible SQL injection issue",
            },
            headers=user["headers"],
        )

        assert create_response.status_code == 201, create_response.text

        investigation_id = create_response.json()["id"]
        reset_investigation_to_pending(investigation_id)

        # pending -> running
        response = client.patch(
            f"/investigations/{investigation_id}/status",
            json={"status": "running"},
            headers=user["headers"],
        )

        assert response.status_code == 200, response.text
        assert response.json()["status"] == "running"

        # running -> completed requires an answer
        response = client.patch(
            f"/investigations/{investigation_id}/status",
            json={
                "status": "completed",
                "answer": "No confirmed issue was identified in this test.",
            },
            headers=user["headers"],
        )

        assert response.status_code == 200, response.text
        assert response.json()["status"] == "completed"


def test_cannot_skip_pending_status():
    with TestClient(app) as client:
        user = register_and_login(client)
        repository = create_repository(client, user)

        created = client.post(
            "/investigations",
            json={
                "repository_id": repository["id"],
                "question": "Investigate authentication failures",
            },
            headers=user["headers"],
        )

        assert created.status_code == 201, created.text

        investigation_id = created.json()["id"]
        reset_investigation_to_pending(investigation_id)

        response = client.patch(
            f"/investigations/{investigation_id}/status",
            json={
                "status": "completed",
                "answer": "Test answer",
            },
            headers=user["headers"],
        )

        assert response.status_code == 409, response.text


def test_completion_requires_answer():
    with TestClient(app) as client:
        user = register_and_login(client)
        repository = create_repository(client, user)

        created = client.post(
            "/investigations",
            json={
                "repository_id": repository["id"],
                "question": "Investigate dependency vulnerabilities",
            },
            headers=user["headers"],
        )

        assert created.status_code == 201, created.text

        investigation_id = created.json()["id"]
        reset_investigation_to_pending(investigation_id)

        running = client.patch(
            f"/investigations/{investigation_id}/status",
            json={"status": "running"},
            headers=user["headers"],
        )

        assert running.status_code == 200, running.text

        response = client.patch(
            f"/investigations/{investigation_id}/status",
            json={"status": "completed"},
            headers=user["headers"],
        )

        assert response.status_code == 422, response.text


def test_other_user_cannot_update_investigation_status():
    with TestClient(app) as client:
        owner = register_and_login(client)
        other_user = register_and_login(client)
        repository = create_repository(client, owner)

        created = client.post(
            "/investigations",
            json={
                "repository_id": repository["id"],
                "question": "Investigate a suspicious code change",
            },
            headers=owner["headers"],
        )

        assert created.status_code == 201, created.text

        investigation_id = created.json()["id"]
        reset_investigation_to_pending(investigation_id)

        response = client.patch(
            f"/investigations/{investigation_id}/status",
            json={"status": "running"},
            headers=other_user["headers"],
        )

        assert response.status_code == 404, response.text


@pytest.fixture(autouse=True)
def mock_investigation_graph(monkeypatch):
    """Prevent API tests from making real Gemini calls."""

    class FakeGraph:
        def invoke(self, state):
            return {
                "answer": "Mock investigation report completed.",
                "combined_evidence": [],
                "citations": [],
                "execution_trace": [
                    "planning_agent",
                    "combine_evidence",
                    "verification_agent",
                    "report_generation_agent",
                    "claim_verification_agent",
                ],
                "verification_result": {
                    "status": "passed",
                    "total_evidence": 0,
                    "verified_count": 0,
                    "rejected_count": 0,
                    "issues": [],
                },
                "claim_verification_result": {
                    "status": "passed",
                    "total_claims": 2,
                    "supported_count": 2,
                    "unsupported_count": 0,
                    "uncertain_count": 0,
                    "claims": [
                        {
                            "claim": "Authentication checks user activity.",
                            "citation_ids": ["E1"],
                            "verdict": "supported",
                            "reason": "Confirmed by supplied code evidence.",
                        },
                        {
                            "claim": "Invalid users are rejected.",
                            "citation_ids": ["E2"],
                            "verdict": "supported",
                            "reason": "Confirmed by supplied code evidence.",
                        },
                    ],
                    "issues": [],
                },
            }

    monkeypatch.setattr(
        "app.agents.investigation_graph.create_investigation_graph",
        lambda db: FakeGraph(),
    )
