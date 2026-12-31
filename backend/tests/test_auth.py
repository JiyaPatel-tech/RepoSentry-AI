from datetime import datetime, timedelta, timezone
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
import jwt
from app.security import ALGORITHM, SECRET_KEY, create_access_token
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def create_test_user(client):
    email = f"analyst_{uuid4().hex[:10]}@example.com"
    password = "TestPassword123!"

    response = client.post(
        "/auth/register",
        json={
            "full_name": "Test Analyst",
            "email": email,
            "password": password,
        },
    )

    assert response.status_code in (200, 201), response.text
    return email, password


def test_register_and_login():
    with TestClient(app) as client:
        email, password = create_test_user(client)

        response = client.post(
            "/auth/login",
            data={
                "username": email,
                "password": password,
            },
        )

        assert response.status_code == 200, response.text
        assert response.json()["access_token"]
        assert response.json()["token_type"].lower() == "bearer"


def test_current_user_requires_authentication():
    with TestClient(app) as client:
        response = client.get("/auth/me")

    assert response.status_code == 401, response.text


def test_current_user_with_valid_token():
    with TestClient(app) as client:
        email, password = create_test_user(client)

        login_response = client.post(
            "/auth/login",
            data={
                "username": email,
                "password": password,
            },
        )

        assert login_response.status_code == 200, login_response.text

        token = login_response.json()["access_token"]

        response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200, response.text
        assert response.json()["email"] == email


def test_login_rejects_wrong_password():
    with TestClient(app) as client:
        email, _ = create_test_user(client)

        response = client.post(
            "/auth/login",
            data={
                "username": email,
                "password": "DefinitelyWrongPassword!",
            },
        )

    assert response.status_code in (400, 401), response.text

def test_expired_token_is_rejected():
    expired_token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    with TestClient(app) as client:
        response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )

    assert response.status_code == 401


def test_invalid_signature_is_rejected():
    token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "incorrect-test-secret-for-signature-validation-32bytes",
        algorithm=ALGORITHM,
    )

    with TestClient(app) as client:
        response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401


def test_malformed_token_is_rejected():
    with TestClient(app) as client:
        response = client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid.token.value"},
        )

    assert response.status_code == 401


def test_token_without_subject_is_rejected():
    token = jwt.encode(
        {
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    with TestClient(app) as client:
        response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401

def test_token_for_nonexistent_user_is_rejected():
    token = jwt.encode(
        {
            "sub": "999999999",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    with TestClient(app) as client:
        response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401

def test_inactive_user_cannot_login():
    with TestClient(app) as client:
        email, password = create_test_user(client)

        with SessionLocal() as db:
            user = db.scalar(
                select(User).where(User.email == email)
            )
            user.is_active = False
            db.commit()

        response = client.post(
            "/auth/login",
            data={
                "username": email,
                "password": password,
            },
        )

    assert response.status_code == 403


def test_inactive_user_cannot_access_protected_route():
    with TestClient(app) as client:
        email, _ = create_test_user(client)

        with SessionLocal() as db:
            user = db.scalar(
                select(User).where(User.email == email)
            )
            user.is_active = False
            user_id = user.id
            db.commit()

        token = create_access_token(str(user_id))

        response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401


def test_register_rejects_duplicate_email():
    with TestClient(app) as client:
        email, _ = create_test_user(client)

        response = client.post(
            "/auth/register",
            json={
                "full_name": "Another Analyst",
                "email": email,
                "password": "AnotherPassword123!",
            },
        )

    assert response.status_code == 409, response.text

def test_register_rejects_duplicate_email():
    with TestClient(app) as client:
        email, _ = create_test_user(client)

        response = client.post(
            "/auth/register",
            json={
                "full_name": "Another Analyst",
                "email": email,
                "password": "AnotherPassword123!",
            },
        )

    assert response.status_code == 409, response.text

def test_login_rejects_nonexistent_email():
    with TestClient(app) as client:
        response = client.post(
            "/auth/login",
            data={
                "username": f"missing_{uuid4().hex}@example.com",
                "password": "TestPassword123!",
            },
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."

def test_register_rejects_invalid_email():
    with TestClient(app) as client:
        response = client.post(
            "/auth/register",
            json={
                "full_name": "Test Analyst",
                "email": "not-an-email",
                "password": "TestPassword123!",
            },
        )

    assert response.status_code == 422, response.text

def test_register_rejects_short_password():
    with TestClient(app) as client:
        response = client.post(
            "/auth/register",
            json={
                "full_name": "Test Analyst",
                "email": f"short_{uuid4().hex}@example.com",
                "password": "abc123",
            },
        )

    assert response.status_code == 422, response.text

def test_register_rejects_short_full_name():
    with TestClient(app) as client:
        response = client.post(
            "/auth/register",
            json={
                "full_name": "J",
                "email": f"shortname_{uuid4().hex}@example.com",
                "password": "TestPassword123!",
            },
        )

    assert response.status_code == 422, response.text

