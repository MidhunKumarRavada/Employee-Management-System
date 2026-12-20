
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AttendanceMonthlyVerification(Base):
    __tablename__ = "attendance_monthly_verifications"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
        index=True
    )

    period_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    period_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="verified",
        server_default="verified"
    )

    verified_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    notes: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "period_month",
            "period_year",
            name="uq_employee_monthly_attendance_verification"
        ),
        CheckConstraint(
            "period_month BETWEEN 1 AND 12",
            name="check_verification_month"
        ),
        CheckConstraint(
            "period_year >= 2000",
            name="check_verification_year"
        ),
        CheckConstraint(
            "status IN ('verified')",
            name="check_verification_status"
        ),
    )
