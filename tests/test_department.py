
import uuid
from decimal import Decimal

from app.models.audit_log import AuditLog
from app.models.employee import Employee


def unique_name(prefix="Department"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def create_department(client, headers, name=None):
    return client.post(
        "/departments/",
        headers=headers,
        json={
            "name": name or unique_name(),
            "description": "Test department"
        }
    )


# ---------------- CREATE TESTS ----------------

def test_admin_create_department(client, admin_headers):
    response = create_department(client, admin_headers)

    assert response.status_code == 201
    assert response.json()["name"].startswith("Department-")


def test_hr_create_department(client, hr_headers):
    response = create_department(client, hr_headers)

    assert response.status_code == 201


def test_employee_cannot_create_department(client, employee_headers):
    response = create_department(client, employee_headers)

    assert response.status_code == 403


def test_duplicate_department_name(client, admin_headers):
    name = unique_name()

    first = create_department(client, admin_headers, name)
    second = create_department(client, admin_headers, name)

    assert first.status_code == 201
    assert second.status_code == 409


# ---------------- READ TESTS ----------------

def test_admin_get_all_departments(client, admin_headers):
    create_department(client, admin_headers)

    response = client.get("/departments/", headers=admin_headers)

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_employee_can_get_all_departments(client, employee_headers):
    response = client.get("/departments/", headers=employee_headers)

    assert response.status_code == 200


def test_get_department_by_id(client, admin_headers):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.get(
        f"/departments/{department_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == department_id


def test_get_nonexistent_department(client, admin_headers):
    response = client.get("/departments/999999", headers=admin_headers)

    assert response.status_code == 404


# ---------------- UPDATE TESTS ----------------

def test_admin_update_department(client, admin_headers):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.put(
        f"/departments/{department_id}",
        headers=admin_headers,
        json={
            "name": unique_name("Updated"),
            "description": "Updated description"
        }
    )

    assert response.status_code == 200
    assert response.json()["description"] == "Updated description"


def test_hr_partial_update_department(client, hr_headers):
    created = create_department(client, hr_headers)
    department_id = created.json()["id"]

    response = client.patch(
        f"/departments/{department_id}",
        headers=hr_headers,
        json={"description": "Partially updated"}
    )

    assert response.status_code == 200
    assert response.json()["description"] == "Partially updated"


def test_employee_cannot_update_department(client, employee_headers, admin_headers):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.patch(
        f"/departments/{department_id}",
        headers=employee_headers,
        json={"description": "Unauthorized update"}
    )

    assert response.status_code == 403


def test_empty_department_patch(client, admin_headers):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.patch(
        f"/departments/{department_id}",
        headers=admin_headers,
        json={}
    )

    assert response.status_code == 400


def test_update_nonexistent_department(client, admin_headers):
    response = client.put(
        "/departments/999999",
        headers=admin_headers,
        json={
            "name": unique_name(),
            "description": "Not found"
        }
    )

    assert response.status_code == 404


# ---------------- DELETE TESTS ----------------

def test_hr_cannot_delete_department(client, hr_headers, admin_headers):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.delete(
        f"/departments/{department_id}",
        headers=hr_headers
    )

    assert response.status_code == 403


def test_cannot_delete_department_with_employees(
    client,
    admin_headers,
    db_session
):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    employee = Employee(
        first_name="Test",
        last_name="Employee",
        email=f"{uuid.uuid4().hex[:10]}@example.com",
        salary=Decimal("30000.00"),
        department_id=department_id
    )

    db_session.add(employee)
    db_session.commit()

    response = client.delete(
        f"/departments/{department_id}",
        headers=admin_headers
    )

    assert response.status_code == 409


def test_admin_delete_empty_department(client, admin_headers):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.delete(
        f"/departments/{department_id}",
        headers=admin_headers
    )

    assert response.status_code == 204


def test_delete_nonexistent_department(client, admin_headers):
    response = client.delete(
        "/departments/999999",
        headers=admin_headers
    )

    assert response.status_code == 404


# ---------------- AUDIT TESTS ----------------

def test_department_create_audit_log(
    client,
    admin_headers,
    db_session
):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "department",
        AuditLog.resource_id == department_id,
        AuditLog.action == "CREATE"
    ).first()

    assert audit is not None


def test_department_update_audit_log(
    client,
    admin_headers,
    db_session
):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    client.patch(
        f"/departments/{department_id}",
        headers=admin_headers,
        json={"description": "Audit test update"}
    )

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "department",
        AuditLog.resource_id == department_id,
        AuditLog.action == "UPDATE"
    ).first()

    assert audit is not None


def test_department_delete_audit_log(
    client,
    admin_headers,
    db_session
):
    created = create_department(client, admin_headers)
    department_id = created.json()["id"]

    response = client.delete(
        f"/departments/{department_id}",
        headers=admin_headers
    )

    assert response.status_code == 204

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "department",
        AuditLog.resource_id == department_id,
        AuditLog.action == "DELETE"
    ).first()

    assert audit is not None
