
from datetime import date, timedelta
from decimal import Decimal

from app.models.salary import SalaryStructure
from app.models.audit_log import AuditLog


def salary_payload(employee_id, **overrides):
    payload = {
        "employee_id": employee_id,
        "basic_salary": 30000,
        "house_allowance": 5000,
        "transport_allowance": 2000,
        "other_allowances": 3000,
        "fixed_deductions": 1000,
        "effective_from": (date.today() - timedelta(days=10)).isoformat()
    }
    payload.update(overrides)
    return payload


def create_salary(client, admin_headers, employee_id, **overrides):
    response = client.post(
        "/salary/",
        json=salary_payload(employee_id, **overrides),
        headers=admin_headers
    )
    assert response.status_code == 201, response.text
    return response.json()


# ---------------- CREATE SALARY ----------------

def test_admin_can_create_salary(
    client, admin_headers, existing_employee
):
    response = client.post(
        "/salary/",
        json=salary_payload(existing_employee.id),
        headers=admin_headers
    )

    assert response.status_code == 201
    assert response.json()["employee_id"] == existing_employee.id
    assert Decimal(response.json()["basic_salary"]) == Decimal("30000.00")


def test_hr_can_create_salary(
    client, hr_headers, existing_employee
):
    response = client.post(
        "/salary/",
        json=salary_payload(existing_employee.id),
        headers=hr_headers
    )

    assert response.status_code == 201


def test_employee_cannot_create_salary(
    client, employee_headers, existing_employee
):
    response = client.post(
        "/salary/",
        json=salary_payload(existing_employee.id),
        headers=employee_headers
    )

    assert response.status_code == 403


def test_salary_rejects_nonexistent_employee(client, admin_headers):
    response = client.post(
        "/salary/",
        json=salary_payload(999999),
        headers=admin_headers
    )

    assert response.status_code == 404


def test_salary_rejects_invalid_basic_salary(
    client, admin_headers, existing_employee
):
    response = client.post(
        "/salary/",
        json=salary_payload(existing_employee.id, basic_salary=-100),
        headers=admin_headers
    )

    assert response.status_code == 422


def test_salary_creation_creates_audit_log(
    client, admin_headers, existing_employee, db_session
):
    salary = create_salary(
        client, admin_headers, existing_employee.id
    )

    audit = db_session.query(AuditLog).filter_by(
        resource_type="salary_structure",
        resource_id=salary["id"],
        action="CREATE"
    ).first()

    assert audit is not None


# ---------------- SALARY HISTORY ----------------

def test_new_salary_closes_previous_salary(
    client, admin_headers, existing_employee, db_session
):
    first_start = date.today() - timedelta(days=60)
    second_start = date.today() - timedelta(days=30)

    first = create_salary(
        client,
        admin_headers,
        existing_employee.id,
        effective_from=first_start.isoformat()
    )

    second = create_salary(
        client,
        admin_headers,
        existing_employee.id,
        basic_salary=35000,
        effective_from=second_start.isoformat()
    )

    db_session.refresh(
        db_session.get(SalaryStructure, first["id"])
    )

    previous = db_session.get(SalaryStructure, first["id"])

    assert Decimal(second["basic_salary"]) == Decimal("35000.00")
    assert previous.effective_to == second_start - timedelta(days=1)


def test_salary_change_creates_update_audit(
    client, admin_headers, existing_employee, db_session
):
    first_start = date.today() - timedelta(days=60)
    second_start = date.today() - timedelta(days=30)

    first = create_salary(
        client, admin_headers, existing_employee.id,
        effective_from=first_start.isoformat()
    )

    create_salary(
        client, admin_headers, existing_employee.id,
        basic_salary=35000,
        effective_from=second_start.isoformat()
    )

    audit = db_session.query(AuditLog).filter_by(
        resource_type="salary_structure",
        resource_id=first["id"],
        action="UPDATE"
    ).first()

    assert audit is not None


def test_salary_rejects_overlapping_effective_date(
    client, admin_headers, existing_employee
):
    start = date.today() - timedelta(days=30)

    create_salary(
        client, admin_headers, existing_employee.id,
        effective_from=start.isoformat()
    )

    response = client.post(
        "/salary/",
        json=salary_payload(
            existing_employee.id,
            effective_from=start.isoformat()
        ),
        headers=admin_headers
    )

    assert response.status_code == 409


def test_admin_can_view_current_salary(
    client, admin_headers, existing_employee
):
    create_salary(client, admin_headers, existing_employee.id)

    response = client.get(
        f"/salary/{existing_employee.id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["employee_id"] == existing_employee.id


def test_missing_current_salary_returns_404(
    client, admin_headers, existing_employee
):
    response = client.get(
        f"/salary/{existing_employee.id}",
        headers=admin_headers
    )

    assert response.status_code == 404


def test_admin_can_view_salary_history(
    client, admin_headers, existing_employee
):
    create_salary(client, admin_headers, existing_employee.id)

    response = client.get(
        f"/salary/{existing_employee.id}/history",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_employee_cannot_view_salary_history(
    client, employee_headers, existing_employee
):
    response = client.get(
        f"/salary/{existing_employee.id}/history",
        headers=employee_headers
    )

    assert response.status_code == 403


# ---------------- UPDATE RESTRICTIONS ----------------

def test_direct_salary_update_is_rejected(
    client, admin_headers, existing_employee
):
    response = client.patch(
        f"/salary/{existing_employee.id}",
        headers=admin_headers
    )

    assert response.status_code == 409


# ---------------- DEACTIVATION ----------------

def test_hr_cannot_deactivate_salary(
    client, hr_headers, admin_headers, existing_employee
):
    create_salary(client, admin_headers, existing_employee.id)

    response = client.patch(
        f"/salary/{existing_employee.id}/deactivate",
        headers=hr_headers
    )

    assert response.status_code == 403


def test_admin_can_deactivate_salary(
    client, admin_headers, existing_employee
):
    create_salary(client, admin_headers, existing_employee.id)

    response = client.patch(
        f"/salary/{existing_employee.id}/deactivate",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_salary_deactivation_creates_audit(
    client, admin_headers, existing_employee, db_session
):
    salary = create_salary(
        client, admin_headers, existing_employee.id
    )

    response = client.patch(
        f"/salary/{existing_employee.id}/deactivate",
        headers=admin_headers
    )

    assert response.status_code == 200

    audit = db_session.query(AuditLog).filter_by(
        resource_type="salary_structure",
        resource_id=salary["id"],
        action="DEACTIVATE"
    ).first()

    assert audit is not None
