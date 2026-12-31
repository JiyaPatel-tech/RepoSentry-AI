
from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200


def test_database_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health/database")

    assert response.status_code == 200
