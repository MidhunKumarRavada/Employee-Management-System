
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class PayrollGenerateRequest(BaseModel):
    period_month: int = Field(ge=1, le=12)
    period_year: int = Field(ge=2000, le=2100)
    employee_id: int | None = Field(default=None, gt=0)


class PayrollResponse(BaseModel):
    id: int
    employee_id: int
    salary_structure_id: int

    period_month: int
    period_year: int

    working_days: int
    present_days: int
    paid_leave_days: int
    unpaid_leave_days: int
    absent_days: int
    payable_days: int

    basic_salary: Decimal
    house_allowance: Decimal
    transport_allowance: Decimal
    other_allowances: Decimal
    gross_salary: Decimal

    fixed_deductions: Decimal
    unpaid_leave_deduction: Decimal
    absence_deduction: Decimal
    total_deductions: Decimal
    net_salary: Decimal

    status: Literal["draft", "approved", "paid"]
    approved_by: int | None
    approved_at: datetime | None
    paid_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PayrollStatusUpdate(BaseModel):
    status: Literal["approved", "paid"]
