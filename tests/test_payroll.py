
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal

import pytest

from app.models.payroll import Payroll
from app.models.salary import SalaryStructure
from app.models.audit_log import AuditLog


# --------------------------------------------------
# Helpers
# --------------------------------------------------

def previous_month():
    today = date.today()
    first_day = today.replace(day=1)
    last_day_previous_month = first_day - timedelta(days=1)

    return last_day_previous_month.month, last_day_previous_month.year


def create_salary(db_session, employee_id):
    salary = SalaryStructure(
        employee_id=employee_id,
        basic_salary=Decimal("30000.00"),
        house_allowance=Decimal("5000.00"),
        transport_allowance=Decimal("2000.00"),
        other_allowances=Decimal("3000.00"),
        fixed_deductions=Decimal("1000.00"),
        effective_from=date(2020, 1, 1),
        effective_to=None,
        is_active=True,
    )

    db_session.add(salary)
    db_session.flush()

    return salary


def create_payroll(
    db_session,
    employee_id,
    status="draft",
):
    month, year = previous_month()

    salary = create_salary(db_session, employee_id)

    payroll = Payroll(
        employee_id=employee_id,
        salary_structure_id=salary.id,
        period_month=month,
        period_year=year,

        working_days=26,
        present_days=20,
        paid_leave_days=2,
        unpaid_leave_days=1,
        absent_days=3,
        payable_days=22,

        basic_salary=Decimal("30000.00"),
        house_allowance=Decimal("5000.00"),
        transport_allowance=Decimal("2000.00"),
        other_allowances=Decimal("3000.00"),
        gross_salary=Decimal("40000.00"),

        fixed_deductions=Decimal("1000.00"),
        unpaid_leave_deduction=Decimal("1538.46"),
        absence_deduction=Decimal("4615.38"),
        total_deductions=Decimal("7153.84"),
        net_salary=Decimal("32846.16"),

        status=status,
    )

    db_session.add(payroll)
    db_session.flush()

    return payroll


# --------------------------------------------------
# Generate Payroll
# --------------------------------------------------

def test_employee_cannot_generate_payroll(
    client,
    linked_employee,
):
    month, year = previous_month()

    response = client.post(
        "/payroll/generate",
        json={
            "period_month": month,
            "period_year": year,
        },
        headers=linked_employee["headers"],
    )

    assert response.status_code == 403


def test_generate_payroll_value_error(
    client,
    admin_headers,
    monkeypatch,
):
    from app.routers import payroll as payroll_router

    def fake_generate(*args, **kwargs):
        raise ValueError("Attendance is not verified")

    monkeypatch.setattr(
        payroll_router,
        "generate_employee_payroll",
        fake_generate,
    )

    month, year = previous_month()

    response = client.post(
        "/payroll/generate",
        json={
            "period_month": month,
            "period_year": year,
            "employee_id": 1,
        },
        headers=admin_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Attendance is not verified"


def test_admin_can_generate_payroll(
    client,
    db_session,
    admin_headers,
    existing_employee,
    monkeypatch,
):
    from app.routers import payroll as payroll_router

    def fake_generate(db, employee_id, year, month, commit=False):
        salary = create_salary(db, employee_id)

        payroll = Payroll(
            employee_id=employee_id,
            salary_structure_id=salary.id,
            period_month=month,
            period_year=year,
            working_days=26,
            present_days=26,
            paid_leave_days=0,
            unpaid_leave_days=0,
            absent_days=0,
            payable_days=26,
            basic_salary=Decimal("30000.00"),
            house_allowance=Decimal("5000.00"),
            transport_allowance=Decimal("2000.00"),
            other_allowances=Decimal("3000.00"),
            gross_salary=Decimal("40000.00"),
            fixed_deductions=Decimal("1000.00"),
            unpaid_leave_deduction=Decimal("0.00"),
            absence_deduction=Decimal("0.00"),
            total_deductions=Decimal("1000.00"),
            net_salary=Decimal("39000.00"),
            status="draft",
        )

        db.add(payroll)
        return payroll

    monkeypatch.setattr(
        payroll_router,
        "generate_employee_payroll",
        fake_generate,
    )

    month, year = previous_month()

    response = client.post(
        "/payroll/generate",
        json={
            "period_month": month,
            "period_year": year,
            "employee_id": existing_employee.id,
        },
        headers=admin_headers,
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert len(data) == 1
    assert data[0]["employee_id"] == existing_employee.id
    assert data[0]["status"] == "draft"
    assert Decimal(data[0]["gross_salary"]) == Decimal("40000.00")

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "payroll",
        AuditLog.resource_id == data[0]["id"],
        AuditLog.action == "GENERATE",
    ).first()

    assert audit is not None


def test_generate_payroll_requires_valid_month(
    client,
    admin_headers,
):
    response = client.post(
        "/payroll/generate",
        json={
            "period_month": 13,
            "period_year": 2026,
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


# --------------------------------------------------
# Employee Payroll History
# --------------------------------------------------

def test_employee_can_view_own_payroll(
    client,
    db_session,
    linked_employee,
):
    employee = linked_employee["employee"]

    payroll = create_payroll(
        db_session,
        employee.id,
        status="approved",
    )

    response = client.get(
        "/payroll/me",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["id"] == payroll.id


def test_employee_cannot_view_draft_payroll(
    client,
    db_session,
    linked_employee,
):
    employee = linked_employee["employee"]

    create_payroll(
        db_session,
        employee.id,
        status="draft",
    )

    response = client.get(
        "/payroll/me",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 200
    assert response.json() == []


def test_employee_cannot_view_another_employee_payslip(
    client,
    db_session,
    linked_employee,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
        status="approved",
    )

    response = client.get(
        f"/payroll/me/{payroll.id}",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 404


def test_employee_cannot_view_draft_payslip(
    client,
    db_session,
    linked_employee,
):
    employee = linked_employee["employee"]

    payroll = create_payroll(
        db_session,
        employee.id,
        status="draft",
    )

    response = client.get(
        f"/payroll/me/{payroll.id}",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 404


# --------------------------------------------------
# Admin / HR Payroll Listing
# --------------------------------------------------

def test_admin_can_view_all_payrolls(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
    )

    response = client.get(
        "/payroll/",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert any(
        item["id"] == payroll.id
        for item in response.json()
    )


def test_hr_can_view_all_payrolls(
    client,
    hr_headers,
):
    response = client.get(
        "/payroll/",
        headers=hr_headers,
    )

    assert response.status_code == 200


def test_employee_cannot_view_all_payrolls(
    client,
    linked_employee,
):
    response = client.get(
        "/payroll/",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 403


def test_admin_can_filter_payrolls_by_employee(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
    )

    response = client.get(
        f"/payroll/?employee_id={existing_employee.id}",
        headers=admin_headers,
    )

    assert response.status_code == 200

    assert all(
        item["employee_id"] == existing_employee.id
        for item in response.json()
    )


def test_admin_can_get_payroll_by_id(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
    )

    response = client.get(
        f"/payroll/{payroll.id}",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == payroll.id


def test_nonexistent_payroll_returns_404(
    client,
    admin_headers,
):
    response = client.get(
        "/payroll/999999",
        headers=admin_headers,
    )

    assert response.status_code == 404


# --------------------------------------------------
# Approve Payroll
# --------------------------------------------------

def test_employee_cannot_approve_payroll(
    client,
    db_session,
    linked_employee,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
    )

    response = client.patch(
        f"/payroll/{payroll.id}/approve",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 403


def test_admin_can_approve_payroll(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
    )

    response = client.patch(
        f"/payroll/{payroll.id}/approve",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["approved_by"] is not None
    assert response.json()["approved_at"] is not None

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "payroll",
        AuditLog.resource_id == payroll.id,
        AuditLog.action == "APPROVE",
    ).first()

    assert audit is not None


def test_cannot_approve_already_approved_payroll(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
        status="approved",
    )

    response = client.patch(
        f"/payroll/{payroll.id}/approve",
        headers=admin_headers,
    )

    assert response.status_code == 409


def test_approving_nonexistent_payroll_returns_404(
    client,
    admin_headers,
):
    response = client.patch(
        "/payroll/999999/approve",
        headers=admin_headers,
    )

    assert response.status_code == 404


# --------------------------------------------------
# Mark Payroll as Paid
# --------------------------------------------------

def test_admin_can_mark_payroll_as_paid(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
        status="approved",
    )

    response = client.patch(
        f"/payroll/{payroll.id}/mark-paid",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "paid"
    assert response.json()["paid_at"] is not None

    audit = db_session.query(AuditLog).filter(
        AuditLog.resource_type == "payroll",
        AuditLog.resource_id == payroll.id,
        AuditLog.action == "MARK_PAID",
    ).first()

    assert audit is not None


def test_cannot_mark_draft_payroll_as_paid(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
        status="draft",
    )

    response = client.patch(
        f"/payroll/{payroll.id}/mark-paid",
        headers=admin_headers,
    )

    assert response.status_code == 409


def test_cannot_mark_paid_payroll_as_paid_again(
    client,
    db_session,
    admin_headers,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
        status="paid",
    )

    response = client.patch(
        f"/payroll/{payroll.id}/mark-paid",
        headers=admin_headers,
    )

    assert response.status_code == 409


def test_employee_cannot_mark_payroll_as_paid(
    client,
    db_session,
    linked_employee,
    existing_employee,
):
    payroll = create_payroll(
        db_session,
        existing_employee.id,
        status="approved",
    )

    response = client.patch(
        f"/payroll/{payroll.id}/mark-paid",
        headers=linked_employee["headers"],
    )

    assert response.status_code == 403
