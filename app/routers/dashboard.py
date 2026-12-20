
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.core.dependencies import require_roles

from app.models.user import User
from app.models.employee import Employee
from app.models.department import Department
from app.models.attendance import Attendance
from app.models.leave import Leave
from app.models.project import Project, ProjectAssignment
from app.models.payroll import Payroll

from app.schemas.dashboard import (
    AdminDashboardResponse,
    EmployeeDashboardResponse,
    DepartmentEmployeeCount,
    PayrollDashboardSummary,
)


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


# 1. Admin / HR Dashboard
@router.get(
    "/admin",
    response_model=AdminDashboardResponse,
)
def get_admin_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr")),
):

    today = date.today()
    current_month = today.month
    current_year = today.year

    # Employee statistics
    total_employees = db.query(Employee).count()

    active_employees = db.query(Employee).filter(
        Employee.is_active == True
    ).count()

    inactive_employees = total_employees - active_employees

    total_departments = db.query(Department).count()

    # Today's attendance statistics
    present_today = db.query(Attendance).filter(
        Attendance.attendance_date == today,
        Attendance.status == "present",
        Attendance.check_out.isnot(None),
    ).count()

    incomplete_today = db.query(Attendance).filter(
        Attendance.attendance_date == today,
        Attendance.status == "present",
        Attendance.check_out.is_(None),
    ).count()

    absent_today = db.query(Attendance).filter(
        Attendance.attendance_date == today,
        Attendance.status == "absent",
    ).count()

    # Leave statistics
    pending_leaves = db.query(Leave).filter(
        Leave.status == "pending"
    ).count()

    approved_leaves = db.query(Leave).filter(
        Leave.status == "approved"
    ).count()

    rejected_leaves = db.query(Leave).filter(
        Leave.status == "rejected"
    ).count()

    # Project statistics
    total_projects = db.query(Project).count()

    active_projects = db.query(Project).filter(
        Project.status == "active"
    ).count()

    completed_projects = db.query(Project).filter(
        Project.status == "completed"
    ).count()

    planned_projects = db.query(Project).filter(
        Project.status == "planned"
    ).count()

    # Department-wise employee distribution
    department_distribution = (
        db.query(
            Department.id.label("department_id"),
            Department.name.label("department_name"),
            func.count(Employee.id).label("employee_count"),
        )
        .outerjoin(
            Employee,
            Employee.department_id == Department.id,
        )
        .group_by(
            Department.id,
            Department.name,
        )
        .order_by(Department.name)
        .all()
    )

    department_data = [
        DepartmentEmployeeCount(
            department_id=row.department_id,
            department_name=row.department_name,
            employee_count=row.employee_count,
        )
        for row in department_distribution
    ]

    # Payroll statistics for the current month
    payroll_query = db.query(Payroll).filter(
        Payroll.period_month == current_month,
        Payroll.period_year == current_year,
    )

    payroll_total = payroll_query.count()

    draft_count = payroll_query.filter(
        Payroll.status == "draft"
    ).count()

    approved_count = payroll_query.filter(
        Payroll.status == "approved"
    ).count()

    paid_count = payroll_query.filter(
        Payroll.status == "paid"
    ).count()

    payroll_totals = payroll_query.with_entities(
        func.coalesce(func.sum(Payroll.gross_salary), 0),
        func.coalesce(func.sum(Payroll.total_deductions), 0),
        func.coalesce(func.sum(Payroll.net_salary), 0),
    ).one()

    payroll_summary = PayrollDashboardSummary(
        total_records=payroll_total,
        draft_count=draft_count,
        approved_count=approved_count,
        paid_count=paid_count,
        total_gross_salary=payroll_totals[0],
        total_deductions=payroll_totals[1],
        total_net_salary=payroll_totals[2],
    )

    return AdminDashboardResponse(
        total_employees=total_employees,
        active_employees=active_employees,
        inactive_employees=inactive_employees,
        total_departments=total_departments,

        present_today=present_today,
        absent_today=absent_today,
        incomplete_today=incomplete_today,

        pending_leaves=pending_leaves,
        approved_leaves=approved_leaves,
        rejected_leaves=rejected_leaves,

        total_projects=total_projects,
        active_projects=active_projects,
        completed_projects=completed_projects,
        planned_projects=planned_projects,

        department_distribution=department_data,
        payroll=payroll_summary,
    )


# 2. Employee Dashboard
@router.get(
    "/me",
    response_model=EmployeeDashboardResponse,
)
def get_employee_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee")),
):

    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not linked to an employee record",
        )

    employee = db.query(Employee).filter(
        Employee.id == current_user.employee_id,
        Employee.is_active == True,
    ).first()

    if not employee:
        raise HTTPException(
            status_code=404,
            detail="Active employee record not found",
        )

    today = date.today()

    # Current month's attendance
    attendance_query = db.query(Attendance).filter(
        Attendance.employee_id == employee.id,
        Attendance.attendance_date >= today.replace(day=1),
        Attendance.attendance_date <= today,
    )

    attendance_present = attendance_query.filter(
        Attendance.status == "present",
        Attendance.check_out.isnot(None),
    ).count()

    attendance_incomplete = attendance_query.filter(
        Attendance.status == "present",
        Attendance.check_out.is_(None),
    ).count()

    attendance_absent = attendance_query.filter(
        Attendance.status == "absent"
    ).count()

    # Leave statistics
    leave_query = db.query(Leave).filter(
        Leave.employee_id == employee.id
    )

    pending_leaves = leave_query.filter(
        Leave.status == "pending"
    ).count()

    approved_leaves = leave_query.filter(
        Leave.status == "approved"
    ).count()

    rejected_leaves = leave_query.filter(
        Leave.status == "rejected"
    ).count()

    # Project statistics
    assigned_projects_query = (
        db.query(Project)
        .join(
            ProjectAssignment,
            Project.id == ProjectAssignment.project_id,
        )
        .filter(
            ProjectAssignment.employee_id == employee.id
        )
    )

    assigned_projects = assigned_projects_query.count()

    active_projects = assigned_projects_query.filter(
        Project.status == "active"
    ).count()

    # Latest visible payroll
    latest_payroll = (
        db.query(Payroll)
        .filter(
            Payroll.employee_id == employee.id,
            Payroll.status.in_(["approved", "paid"]),
        )
        .order_by(
            Payroll.period_year.desc(),
            Payroll.period_month.desc(),
        )
        .first()
    )

    return EmployeeDashboardResponse(
        employee_id=employee.id,
        employee_name=(
            f"{employee.first_name} {employee.last_name}"
        ),

        attendance_present=attendance_present,
        attendance_absent=attendance_absent,
        attendance_incomplete=attendance_incomplete,

        pending_leaves=pending_leaves,
        approved_leaves=approved_leaves,
        rejected_leaves=rejected_leaves,

        assigned_projects=assigned_projects,
        active_projects=active_projects,

        latest_payroll_status=(
            latest_payroll.status if latest_payroll else None
        ),

        latest_payroll_net_salary=(
            latest_payroll.net_salary if latest_payroll else None
        ),
    )
