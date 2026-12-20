
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.attendance import Attendance
from app.models.attendance_verification import AttendanceMonthlyVerification
from app.models.leave import Leave
from app.models.salary import SalaryStructure
from app.services.payroll_service import (
    generate_employee_payroll,
    get_working_dates,
    money,
)


def previous_month():
    today = date.today()
    first_day = today.replace(day=1)
    previous_month_end = first_day - timedelta(days=1)

    return previous_month_end.month, previous_month_end.year


def setup_verified_month(
    db_session,
    employee_id,
    verified_by,
    month,
    year,
    present_count=20,
    paid_leave_count=2,
    unpaid_leave_count=1,
):
    start_date = date(year, month, 1)
    end_date = date(
        year,
        month,
        __import__("calendar").monthrange(year, month)[1],
    )

    working_dates = sorted(get_working_dates(year, month))

    # Create salary covering the complete month.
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

    present_dates = working_dates[:present_count]
    remaining_dates = working_dates[present_count:]

    paid_dates = remaining_dates[:paid_leave_count]
    unpaid_dates = remaining_dates[
        paid_leave_count:paid_leave_count + unpaid_leave_count
    ]

    # Create attendance for every working day.
    for attendance_date in working_dates:
        if attendance_date in present_dates:
            check_in = datetime.combine(
                attendance_date,
                time(9, 0),
                tzinfo=timezone.utc,
            )
            check_out = datetime.combine(
                attendance_date,
                time(17, 0),
                tzinfo=timezone.utc,
            )

            attendance = Attendance(
                employee_id=employee_id,
                attendance_date=attendance_date,
                status="present",
                check_in=check_in,
                check_out=check_out,
            )
        else:
            attendance = Attendance(
                employee_id=employee_id,
                attendance_date=attendance_date,
                status="absent",
                check_in=None,
                check_out=None,
            )

        db_session.add(attendance)

    # Create approved paid leave records.
    for leave_date in paid_dates:
        db_session.add(
            Leave(
                employee_id=employee_id,
                leave_type="earned",
                start_date=leave_date,
                end_date=leave_date,
                reason="Approved paid leave",
                status="approved",
                is_paid=True,
                reviewed_by=verified_by,
            )
        )

    # Create approved unpaid leave records.
    for leave_date in unpaid_dates:
        db_session.add(
            Leave(
                employee_id=employee_id,
                leave_type="casual",
                start_date=leave_date,
                end_date=leave_date,
                reason="Approved unpaid leave",
                status="approved",
                is_paid=False,
                reviewed_by=verified_by,
            )
        )

    # Attendance must be verified before payroll generation.
    db_session.add(
        AttendanceMonthlyVerification(
            employee_id=employee_id,
            period_month=month,
            period_year=year,
            status="verified",
            verified_by=verified_by,
            notes="Verified for payroll testing",
        )
    )

    db_session.flush()

    return {
        "working_days": len(working_dates),
        "present_days": len(present_dates),
        "paid_leave_days": len(paid_dates),
        "unpaid_leave_days": len(unpaid_dates),
        "absent_days": (
            len(working_dates)
            - len(present_dates)
            - len(paid_dates)
            - len(unpaid_dates)
        ),
    }


# --------------------------------------------------
# Payroll Calculation Tests
# --------------------------------------------------

def test_payroll_requires_verified_attendance(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]

    with pytest.raises(
        ValueError,
        match="not verified",
    ):
        generate_employee_payroll(
            db=db_session,
            employee_id=employee.id,
            year=year,
            month=month,
            commit=False,
        )


def test_payroll_calculates_salary_and_deductions_correctly(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    expected = setup_verified_month(
        db_session=db_session,
        employee_id=employee.id,
        verified_by=user.id,
        month=month,
        year=year,
    )

    payroll = generate_employee_payroll(
        db=db_session,
        employee_id=employee.id,
        year=year,
        month=month,
        commit=False,
    )

    gross_salary = Decimal("40000.00")
    daily_rate = gross_salary / Decimal(expected["working_days"])

    expected_unpaid_deduction = money(
        daily_rate * Decimal(expected["unpaid_leave_days"])
    )

    expected_absence_deduction = money(
        daily_rate * Decimal(expected["absent_days"])
    )

    expected_total_deductions = money(
        Decimal("1000.00")
        + expected_unpaid_deduction
        + expected_absence_deduction
    )

    expected_net_salary = money(
        gross_salary - expected_total_deductions
    )

    assert payroll.status == "draft"

    assert payroll.working_days == expected["working_days"]
    assert payroll.present_days == expected["present_days"]
    assert payroll.paid_leave_days == expected["paid_leave_days"]
    assert payroll.unpaid_leave_days == expected["unpaid_leave_days"]
    assert payroll.absent_days == expected["absent_days"]

    assert payroll.payable_days == (
        expected["present_days"] + expected["paid_leave_days"]
    )

    assert payroll.gross_salary == gross_salary
    assert payroll.unpaid_leave_deduction == expected_unpaid_deduction
    assert payroll.absence_deduction == expected_absence_deduction
    assert payroll.total_deductions == expected_total_deductions
    assert payroll.net_salary == expected_net_salary


def test_payroll_prevents_duplicate_generation(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session=db_session,
        employee_id=employee.id,
        verified_by=user.id,
        month=month,
        year=year,
    )

    generate_employee_payroll(
        db=db_session,
        employee_id=employee.id,
        year=year,
        month=month,
        commit=False,
    )

    db_session.flush()

    with pytest.raises(
        ValueError,
        match="already exists",
    ):
        generate_employee_payroll(
            db=db_session,
            employee_id=employee.id,
            year=year,
            month=month,
            commit=False,
        )



def test_present_attendance_takes_precedence_over_paid_leave(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session,
        employee.id,
        user.id,
        month,
        year,
    )

    first_working_date = sorted(get_working_dates(year, month))[0]

    # This date already has present attendance.
    # Adding paid leave on the same date must not count it twice.
    db_session.add(
        Leave(
            employee_id=employee.id,
            leave_type="earned",
            start_date=first_working_date,
            end_date=first_working_date,
            reason="Overlapping paid leave",
            status="approved",
            is_paid=True,
            reviewed_by=user.id,
        )
    )
    db_session.flush()

    payroll = generate_employee_payroll(
        db_session,
        employee.id,
        year,
        month,
        commit=False,
    )

    assert payroll.present_days == 20
    assert payroll.paid_leave_days == 2
    assert payroll.payable_days == 22


def test_approved_leave_without_paid_status_is_rejected(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session,
        employee.id,
        user.id,
        month,
        year,
    )

    first_working_date = sorted(get_working_dates(year, month))[0]

    db_session.add(
        Leave(
            employee_id=employee.id,
            leave_type="casual",
            start_date=first_working_date,
            end_date=first_working_date,
            reason="Leave without payment decision",
            status="approved",
            is_paid=None,
            reviewed_by=user.id,
        )
    )
    db_session.flush()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session,
            employee.id,
            year,
            month,
            commit=False,
        )


def test_salary_must_cover_entire_payroll_month(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session,
        employee.id,
        user.id,
        month,
        year,
    )

    salary = (
        db_session.query(SalaryStructure)
        .filter(SalaryStructure.employee_id == employee.id)
        .one()
    )

    # Salary expires on the first day of the month.
    # It therefore does not cover the complete payroll period.
    salary.effective_to = date(year, month, 1)
    db_session.flush()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session,
            employee.id,
            year,
            month,
            commit=False,
        )


def test_payroll_rejects_current_month(
    db_session,
    linked_employee,
):
    employee = linked_employee["employee"]
    today = date.today()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session,
            employee.id,
            today.year,
            today.month,
            commit=False,
        )


def test_payroll_rejects_future_month(
    db_session,
    linked_employee,
):
    employee = linked_employee["employee"]
    today = date.today()

    next_month = today.replace(day=1) + timedelta(days=32)

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session,
            employee.id,
            next_month.year,
            next_month.month,
            commit=False,
        )



def test_payroll_rejects_missing_salary_structure(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session, employee.id, user.id, month, year
    )

    salary = (
        db_session.query(SalaryStructure)
        .filter(SalaryStructure.employee_id == employee.id)
        .one()
    )
    db_session.delete(salary)
    db_session.flush()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session, employee.id, year, month, commit=False
        )


def test_payroll_rejects_overlapping_salary_structures(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session, employee.id, user.id, month, year
    )

    db_session.add(
        SalaryStructure(
            employee_id=employee.id,
            basic_salary=Decimal("35000.00"),
            house_allowance=Decimal("5000.00"),
            transport_allowance=Decimal("2000.00"),
            other_allowances=Decimal("3000.00"),
            fixed_deductions=Decimal("1000.00"),
            effective_from=date(2020, 1, 1),
            effective_to=None,
            is_active=True,
        )
    )
    db_session.flush()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session, employee.id, year, month, commit=False
        )


def test_payroll_rejects_inactive_employee(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session, employee.id, user.id, month, year
    )

    employee.is_active = False
    db_session.flush()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session, employee.id, year, month, commit=False
        )


def test_pending_and_rejected_leaves_are_not_counted(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session, employee.id, user.id, month, year
    )

    working_dates = sorted(get_working_dates(year, month))

    # These dates are absent in the test setup.
    pending_date = working_dates[-1]
    rejected_date = working_dates[-2]

    for leave_date, leave_status in [
        (pending_date, "pending"),
        (rejected_date, "rejected"),
    ]:
        db_session.add(
            Leave(
                employee_id=employee.id,
                leave_type="casual",
                start_date=leave_date,
                end_date=leave_date,
                reason="Unapproved leave",
                status=leave_status,
                is_paid=True,
                reviewed_by=None,
            )
        )

    db_session.flush()

    payroll = generate_employee_payroll(
        db_session, employee.id, year, month, commit=False
    )

    assert payroll.present_days == 20
    assert payroll.paid_leave_days == 2
    assert payroll.unpaid_leave_days == 1
    expected_absent_days = (
    len(get_working_dates(year, month))
    - payroll.present_days
    - payroll.paid_leave_days
    - payroll.unpaid_leave_days
)

    assert payroll.absent_days == expected_absent_days
    assert payroll.absent_days == 2


def test_payroll_rejects_negative_net_salary(
    db_session,
    linked_employee,
):
    month, year = previous_month()
    employee = linked_employee["employee"]
    user = linked_employee["user"]

    setup_verified_month(
        db_session, employee.id, user.id, month, year
    )

    salary = (
        db_session.query(SalaryStructure)
        .filter(SalaryStructure.employee_id == employee.id)
        .one()
    )

    salary.fixed_deductions = Decimal("50000.00")
    db_session.flush()

    with pytest.raises(ValueError):
        generate_employee_payroll(
            db_session, employee.id, year, month, commit=False
        )
