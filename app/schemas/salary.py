
from datetime import date, datetime
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


class SalaryStructureCreate(BaseModel):
    employee_id: int = Field(gt=0)

    basic_salary: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )

    house_allowance: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    transport_allowance: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    other_allowances: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    fixed_deductions: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    effective_from: date

    @model_validator(mode="after")
    def validate_effective_date(self):
        if self.effective_from > date.today():
            raise ValueError("Effective date cannot be in the future")
        return self


class SalaryStructureUpdate(BaseModel):
    basic_salary: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2
    )

    house_allowance: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    transport_allowance: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    other_allowances: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    fixed_deductions: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )


class SalaryStructureResponse(BaseModel):
    id: int
    employee_id: int

    basic_salary: Decimal
    house_allowance: Decimal
    transport_allowance: Decimal
    other_allowances: Decimal
    fixed_deductions: Decimal

    effective_from: date
    effective_to: date | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
