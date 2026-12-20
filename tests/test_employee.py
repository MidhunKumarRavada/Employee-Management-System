
import pytest

from app.models.user import User
from app.models.employee import Employee
from app.models.audit_log import AuditLog
from app.core.security import create_access_token
from decimal import Decimal

# ---------------- TEST DATA ----------------

@pytest.fixture
def user_factory(db_session):
    def create_user(role, username):
        user = User(
            username=username,
            email=f"{username}@example.com",
            password_hash="not_used_in_these_tests",
            role=role,
            is_active=True
        )

        db_session.add(user)
        db_session.flush()

        return user

    return create_user


@pytest.fixture
def auth_headers():
    def generate_headers(user):
        token = create_access_token(
            data={
                "sub": str(user.id),
                "role": user.role
            }
        )

        return {
            "Authorization": f"Bearer {token}"
        }

    return generate_headers


@pytest.fixture
def admin_headers(user_factory, auth_headers):
    user = user_factory("admin", "pytest_admin")
    return auth_headers(user)


@pytest.fixture
def hr_headers(user_factory, auth_headers):
    user = user_factory("hr", "pytest_hr")
    return auth_headers(user)


@pytest.fixture
def employee_headers(user_factory, auth_headers):
    user = user_factory("employee", "pytest_employee")
    return auth_headers(user)


@pytest.fixture
def existing_employee(db_session):
    employee = Employee(
        first_name="Test",
        last_name="Employee",
        email="existing_employee@example.com",
        phone="9876543210",
        salary=Decimal("30000.00"),
        is_active=True
    )

    db_session.add(employee)
    db_session.flush()

    return employee


def employee_payload(email="new_employee@example.com"):
    return {
        "first_name": "New",
        "last_name": "Employee",
        "email": email,
        "phone": "9876543210",
        "salary": 35000,
        "department_id": None
    }


# ---------------- CREATE EMPLOYEE ----------------

def test_admin_can_create_employee(client, admin_headers, db_session):
    response = client.post(
        "/employees/",
        json=employee_payload(),
        headers=admin_headers
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new_employee@example.com"

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "employee",
        AuditLog.resource_id == response.json()["id"],
        AuditLog.action == "CREATE"
    ).first()

    assert audit is not None


def test_hr_can_create_employee(client, hr_headers):
    response = client.post(
        "/employees/",
        json=employee_payload("hr_created@example.com"),
        headers=hr_headers
    )

    assert response.status_code == 201


def test_employee_cannot_create_employee(client, employee_headers):
    response = client.post(
        "/employees/",
        json=employee_payload(),
        headers=employee_headers
    )

    assert response.status_code == 403


def test_duplicate_employee_email(client, admin_headers):
    first_response = client.post(
        "/employees/",
        json=employee_payload("duplicate@example.com"),
        headers=admin_headers
    )

    assert first_response.status_code == 201

    second_response = client.post(
        "/employees/",
        json=employee_payload("duplicate@example.com"),
        headers=admin_headers
    )

    assert second_response.status_code == 409


def test_invalid_department(client, admin_headers):
    payload = employee_payload("invalid_department@example.com")
    payload["department_id"] = 999999

    response = client.post(
        "/employees/",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 404


def test_invalid_employee_data(client, admin_headers):
    payload = employee_payload("invalid_data@example.com")
    payload["salary"] = -1000

    response = client.post(
        "/employees/",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 422


# ---------------- GET EMPLOYEES ----------------

def test_admin_can_get_all_employees(
    client,
    admin_headers,
    existing_employee
):
    response = client.get(
        "/employees/",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_employee_cannot_get_all_employees(
    client,
    employee_headers
):
    response = client.get(
        "/employees/",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_get_nonexistent_employee(client, admin_headers):
    response = client.get(
        "/employees/999999",
        headers=admin_headers
    )

    assert response.status_code == 404


# ---------------- UPDATE EMPLOYEE ----------------

def test_admin_can_patch_employee(
    client,
    admin_headers,
    existing_employee,
    db_session
):
    response = client.patch(
        f"/employees/{existing_employee.id}",
        json={"first_name": "Updated"},
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == "Updated"

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_id == existing_employee.id,
        AuditLog.action == "UPDATE"
    ).first()

    assert audit is not None


def test_empty_patch_is_rejected(
    client,
    admin_headers,
    existing_employee
):
    response = client.patch(
        f"/employees/{existing_employee.id}",
        json={},
        headers=admin_headers
    )

    assert response.status_code == 400


def test_employee_cannot_update_employee(
    client,
    employee_headers,
    existing_employee
):
    response = client.patch(
        f"/employees/{existing_employee.id}",
        json={"first_name": "Unauthorized"},
        headers=employee_headers
    )

    assert response.status_code == 403


# ---------------- DELETE EMPLOYEE ----------------

def test_hr_cannot_delete_employee(
    client,
    hr_headers,
    existing_employee
):
    response = client.delete(
        f"/employees/{existing_employee.id}",
        headers=hr_headers
    )

    assert response.status_code == 403


def test_admin_can_delete_employee(
    client,
    admin_headers,
    existing_employee,
    db_session
):
    employee_id = existing_employee.id

    response = client.delete(
        f"/employees/{employee_id}",
        headers=admin_headers
    )

    assert response.status_code == 200

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_id == employee_id,
        AuditLog.action == "DELETE"
    ).first()

    assert audit is not None


# ---------------- DEACTIVATE EMPLOYEE ----------------

def test_hr_cannot_deactivate_employee(
    client,
    hr_headers,
    existing_employee
):
    response = client.patch(
        f"/employees/{existing_employee.id}/deactivate",
        headers=hr_headers
    )

    assert response.status_code == 403


def test_admin_can_deactivate_employee(
    client,
    admin_headers,
    existing_employee,
    db_session
):
    response = client.patch(
        f"/employees/{existing_employee.id}/deactivate",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_id == existing_employee.id,
        AuditLog.action == "DEACTIVATE"
    ).first()

    assert audit is not None


def test_deactivate_already_inactive_employee(
    client,
    admin_headers,
    existing_employee
):
    existing_employee.is_active = False

    response = client.patch(
        f"/employees/{existing_employee.id}/deactivate",
        headers=admin_headers
    )

    assert response.status_code == 400
