
import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.attendance import Attendance
from app.models.leave import Leave
from app.models.salary import SalaryStructure
from app.models.payroll import Payroll
from app.models.attendance_verification import AttendanceMonthlyVerification


CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def get_month_dates(year: int, month: int):
    last_day = calendar.monthrange(year, month)[1]

    start_date = date(year, month, 1)
    end_date = date(year, month, last_day)

    return start_date, end_date


def get_working_dates(year: int, month: int) -> set[date]:
    start_date, end_date = get_month_dates(year, month)

    working_dates = set()
    current_date = start_date

    while current_date <= end_date:
        # Monday to Saturday are working days.
        # Sunday is a weekly holiday.
        if current_date.weekday() != 6:
            working_dates.add(current_date)

        current_date = date.fromordinal(
            current_date.toordinal() + 1
        )

    return working_dates


def get_salary_for_payroll(
    db: Session,
    employee_id: int,
    start_date: date,
    end_date: date
) -> SalaryStructure:

    # Find a salary structure that covers the ENTIRE payroll month.
    # Do not filter by is_active: historical salary records must
    # remain usable for historical payroll calculations.
    salary_records = db.query(SalaryStructure).filter(
        SalaryStructure.employee_id == employee_id,
        SalaryStructure.effective_from <= start_date,
        (
            (SalaryStructure.effective_to.is_(None))
            | (SalaryStructure.effective_to >= end_date)
        )
    ).all()

    if len(salary_records) == 0:
        raise ValueError(
            f"No salary structure covers the entire payroll period "
            f"for employee {employee_id} "
            f"({start_date} to {end_date})."
        )

    if len(salary_records) > 1:
        raise ValueError(
            f"Multiple salary structures cover the payroll period "
            f"for employee {employee_id}. "
            "Resolve overlapping salary records before generating payroll."
        )

    return salary_records[0]


def generate_employee_payroll(
    db: Session,
    employee_id: int,
    year: int,
    month: int,
    commit: bool = True,
) -> Payroll:

    today = date.today()

    # 1. Payroll can only be generated for completed months.
    if (year, month) >= (today.year, today.month):
        raise ValueError(
            "Payroll can only be generated for a completed month"
        )

    start_date, end_date = get_month_dates(year, month)

    # 2. Validate employee.
    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active.is_(True),
    ).first()

    if not employee:
        raise ValueError("Active employee not found")

    # 3. Verify monthly attendance before generating payroll.
    verification = db.query(
        AttendanceMonthlyVerification
    ).filter(
        AttendanceMonthlyVerification.employee_id == employee_id,
        AttendanceMonthlyVerification.period_month == month,
        AttendanceMonthlyVerification.period_year == year,
        AttendanceMonthlyVerification.status == "verified",
    ).first()

    if not verification:
        raise ValueError(
            f"Attendance for employee {employee_id} "
            f"is not verified for {month}/{year}. "
            "Verify attendance before generating payroll."
        )

    # 4. Find the salary structure applicable to the entire month.
    salary = get_salary_for_payroll(
        db=db,
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date
    )

    # 5. Prevent duplicate payroll.
    existing_payroll = db.query(Payroll).filter(
        Payroll.employee_id == employee_id,
        Payroll.period_year == year,
        Payroll.period_month == month,
    ).first()

    if existing_payroll:
        raise ValueError("Payroll already exists for this period")

    # 6. Determine scheduled working days.
    working_dates = get_working_dates(year, month)
    working_days = len(working_dates)

    if working_days == 0:
        raise ValueError("No working days found for this period")

    # 7. Retrieve attendance records.
    attendance_records = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.attendance_date >= start_date,
        Attendance.attendance_date <= end_date,
    ).all()

    present_dates = {
        record.attendance_date
        for record in attendance_records
        if record.status == "present"
        and record.attendance_date in working_dates
    }

    # 8. Retrieve approved leave.
    approved_leaves = db.query(Leave).filter(
        Leave.employee_id == employee_id,
        Leave.status == "approved",
        Leave.start_date <= end_date,
        Leave.end_date >= start_date,
    ).all()

    paid_leave_dates = set()
    unpaid_leave_dates = set()

    for leave in approved_leaves:

        if leave.is_paid is None:
            raise ValueError(
                f"Approved leave ID {leave.id} "
                "has no paid/unpaid classification"
            )

        current_date = max(leave.start_date, start_date)
        leave_end = min(leave.end_date, end_date)

        while current_date <= leave_end:

            if current_date in working_dates:
                if leave.is_paid:
                    paid_leave_dates.add(current_date)
                else:
                    unpaid_leave_dates.add(current_date)

            current_date = date.fromordinal(
                current_date.toordinal() + 1
            )

    # Attendance takes precedence if someone worked on a leave date.
    paid_leave_dates -= present_dates
    unpaid_leave_dates -= present_dates

    # Avoid counting a date as both paid and unpaid leave.
    unpaid_leave_dates -= paid_leave_dates

    # 9. Calculate attendance summary.
    present_days = len(present_dates)
    paid_leave_days = len(paid_leave_dates)
    unpaid_leave_days = len(unpaid_leave_dates)

    absent_dates = (
        working_dates
        - present_dates
        - paid_leave_dates
        - unpaid_leave_dates
    )

    absent_days = len(absent_dates)

    payable_days = present_days + paid_leave_days

    # 10. Calculate salary using the selected historical structure.
    basic_salary = Decimal(salary.basic_salary)
    house_allowance = Decimal(salary.house_allowance)
    transport_allowance = Decimal(salary.transport_allowance)
    other_allowances = Decimal(salary.other_allowances)
    fixed_deductions = Decimal(salary.fixed_deductions)

    gross_salary = (
        basic_salary
        + house_allowance
        + transport_allowance
        + other_allowances
    )

    daily_rate = gross_salary / Decimal(working_days)

    unpaid_leave_deduction = money(
        daily_rate * Decimal(unpaid_leave_days)
    )

    absence_deduction = money(
        daily_rate * Decimal(absent_days)
    )

    total_deductions = money(
        fixed_deductions
        + unpaid_leave_deduction
        + absence_deduction
    )

    net_salary = money(gross_salary - total_deductions)

    if net_salary < 0:
        raise ValueError(
            "Net salary cannot be negative. "
            "Review attendance and salary deductions."
        )

    # 11. Create payroll snapshot.
    payroll = Payroll(
        employee_id=employee_id,
        salary_structure_id=salary.id,

        period_month=month,
        period_year=year,

        working_days=working_days,
        present_days=present_days,
        paid_leave_days=paid_leave_days,
        unpaid_leave_days=unpaid_leave_days,
        absent_days=absent_days,
        payable_days=payable_days,

        basic_salary=basic_salary,
        house_allowance=house_allowance,
        transport_allowance=transport_allowance,
        other_allowances=other_allowances,
        gross_salary=money(gross_salary),

        fixed_deductions=fixed_deductions,
        unpaid_leave_deduction=unpaid_leave_deduction,
        absence_deduction=absence_deduction,
        total_deductions=total_deductions,
        net_salary=net_salary,

        status="draft",
    )

    db.add(payroll)

    if commit:
        db.commit()
        db.refresh(payroll)

    return payroll
