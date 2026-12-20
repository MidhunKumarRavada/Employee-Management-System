
from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field, computed_field, model_validator


class AttendanceResponse(BaseModel):
    id: int
    employee_id: int
    attendance_date: date
    check_in: datetime | None = None
    check_out: datetime | None = None

    status: Literal["Present", "Incomplete", "Absent"]

    @model_validator(mode="before")
    @classmethod
    def derive_attendance_status(cls, value):
        if isinstance(value, dict):
            return value

        db_status = getattr(value, "status", None)
        check_out = getattr(value, "check_out", None)

        if db_status == "absent":
            display_status = "Absent"
        elif check_out is None:
            display_status = "Incomplete"
        else:
            display_status = "Present"

        return {
            "id": value.id,
            "employee_id": value.employee_id,
            "attendance_date": value.attendance_date,
            "check_in": value.check_in,
            "check_out": value.check_out,
            "status": display_status,
        }

    @computed_field
    @property
    def working_hours(self) -> float | None:
        if self.check_in is None or self.check_out is None:
            return None

        duration = self.check_out - self.check_in
        return round(duration.total_seconds() / 3600, 2)

    model_config = {"from_attributes": True}



class AttendanceFilter(BaseModel):
    employee_id: int | None = Field(default=None, gt=0)
    attendance_date: date | None = None



class AttendanceReportResponse(BaseModel):
    employee_id: int
    employee_name: str
    attendance_date: date
    check_in: datetime | None=None
    check_out: datetime | None=None
    working_hours: float | None=None
    status: Literal[
    "Present",
    "Incomplete",
    "Absent",
    "Not Recorded"
    ]



class AttendanceDayReview(BaseModel):
    attendance_date: date
    status: Literal[
        "Present",
        "Absent",
        "Incomplete",
        "Not Recorded"
    ]
    check_in: datetime | None = None
    check_out: datetime | None = None


class EmployeeMonthlyAttendanceReview(BaseModel):
    employee_id: int
    employee_name: str

    period_month: int
    period_year: int

    working_days: int
    present_days: int
    absent_days: int
    incomplete_days: int
    unrecorded_days: int

    ready_for_verification: bool

    days: list[AttendanceDayReview]


class AttendanceMonthlyVerificationCreate(BaseModel):
    employee_id: int
    period_month: int = Field(ge=1, le=12)
    period_year: int = Field(ge=2000, le=2100)
    notes: str | None = Field(default=None, max_length=500)


class AttendanceMonthlyVerificationResponse(BaseModel):
    id: int
    employee_id: int
    period_month: int
    period_year: int
    status: str
    verified_by: int
    verified_at: datetime
    notes: str | None = None

    model_config = {"from_attributes": True}



from pydantic import model_validator


class AttendanceCorrectionRequest(BaseModel):
    employee_id: int = Field(gt=0)
    attendance_date: date
    check_in: datetime
    check_out: datetime

    @model_validator(mode="after")
    def validate_times(self):
        if self.check_out <= self.check_in:
            raise ValueError("Check-out must be later than check-in")

        return self
