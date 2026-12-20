
from decimal import Decimal

from pydantic import BaseModel


class DepartmentEmployeeCount(BaseModel):
    department_id: int
    department_name: str
    employee_count: int


class PayrollDashboardSummary(BaseModel):
    total_records: int
    draft_count: int
    approved_count: int
    paid_count: int
    total_gross_salary: Decimal
    total_deductions: Decimal
    total_net_salary: Decimal


class AdminDashboardResponse(BaseModel):
    total_employees: int
    active_employees: int
    inactive_employees: int
    total_departments: int

    present_today: int
    absent_today: int
    incomplete_today: int

    pending_leaves: int
    approved_leaves: int
    rejected_leaves: int

    total_projects: int
    active_projects: int
    completed_projects: int
    planned_projects: int

    department_distribution: list[DepartmentEmployeeCount]
    payroll: PayrollDashboardSummary


class EmployeeDashboardResponse(BaseModel):
    employee_id: int
    employee_name: str

    attendance_present: int
    attendance_absent: int
    attendance_incomplete: int

    pending_leaves: int
    approved_leaves: int
    rejected_leaves: int

    assigned_projects: int
    active_projects: int

    latest_payroll_status: str | None
    latest_payroll_net_salary: Decimal | None
