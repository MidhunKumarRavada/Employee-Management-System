from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Integer,
    Numeric,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Payroll(Base):
    __tablename__ = "payrolls"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "period_year",
            "period_month",
            name="uq_payroll_employee_period",
        ),
        CheckConstraint(
            "period_month BETWEEN 1 AND 12",
            name="check_payroll_month",
        ),
        CheckConstraint(
            "period_year >= 2000",
            name="check_payroll_year",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'paid')",
            name="check_payroll_status",
        ),
        CheckConstraint(
            """
            working_days >= 0 AND
            present_days >= 0 AND
            paid_leave_days >= 0 AND
            unpaid_leave_days >= 0 AND
            absent_days >= 0 AND
            payable_days >= 0
            """,
            name="check_payroll_days",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
        index=True,
    )

    salary_structure_id: Mapped[int] = mapped_column(
        ForeignKey("salary_structures.id"),
        nullable=False,
    )

    # Payroll period
    period_month: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    period_year: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    # Attendance summary
    working_days: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    present_days: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    paid_leave_days: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    unpaid_leave_days: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    absent_days: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    payable_days: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    # Salary snapshot
    basic_salary: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    house_allowance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    transport_allowance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    other_allowances: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    gross_salary: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    # Deductions
    fixed_deductions: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    unpaid_leave_deduction: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    absence_deduction: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    total_deductions: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    net_salary: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    # Payroll status and approval
    status: Mapped[str] = mapped_column(
        String(20), default="draft", nullable=False
    )

    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )