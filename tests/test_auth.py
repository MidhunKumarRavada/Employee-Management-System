
import pytest

from app.models.user import User
from app.core.security import hash_password


@pytest.fixture
def test_user(db_session):
    user = User(
        username="pytest_employee",
        email="pytest_employee@example.com",
        password_hash=hash_password("TestPassword@123"),
        role="employee",
        is_active=True
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def inactive_user(db_session):
    user = User(
        username="pytest_inactive",
        email="pytest_inactive@example.com",
        password_hash=hash_password("TestPassword@123"),
        role="employee",
        is_active=False
    )

    db_session.add(user)
    db_session.flush()

    return user


def test_login_success(client, test_user):
    response = client.post(
        "/auth/login",
        data={
            "username": "pytest_employee",
            "password": "TestPassword@123"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client, test_user):
    response = client.post(
        "/auth/login",
        data={
            "username": "pytest_employee",
            "password": "WrongPassword@123"
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Incorrect username or password"
    )


def test_login_unknown_username(client):
    response = client.post(
        "/auth/login",
        data={
            "username": "unknown_user",
            "password": "TestPassword@123"
        }
    )

    assert response.status_code == 401


def test_login_inactive_user(client, inactive_user):
    response = client.post(
        "/auth/login",
        data={
            "username": "pytest_inactive",
            "password": "TestPassword@123"
        }
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Account is inactive"


def test_get_current_user(client, test_user):
    login_response = client.post(
        "/auth/login",
        data={
            "username": "pytest_employee",
            "password": "TestPassword@123"
        }
    )

    token = login_response.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200
    assert response.json()["username"] == "pytest_employee"


def test_get_current_user_without_token(client):
    response = client.get("/auth/me")

    assert response.status_code == 401
