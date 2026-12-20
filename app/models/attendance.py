
from datetime import date, datetime

from sqlalchemy import (
    Integer,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Attendance(Base):
    __tablename__ = "attendance"

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "attendance_date",
            name="unique_employee_attendance_per_day"
        ),
        CheckConstraint(
            "status IN ('present', 'absent')",
            name="check_attendance_status"
        ),
        CheckConstraint(
            """
            (status = 'present' AND check_in IS NOT NULL)
            OR
            (status = 'absent' AND check_in IS NULL AND check_out IS NULL)
            """,
            name="check_attendance_times"
        ),
    )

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

    attendance_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="present",
        server_default=text("'present'")
    )

    check_in: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    check_out: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
