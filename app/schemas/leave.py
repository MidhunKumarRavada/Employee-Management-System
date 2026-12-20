

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class LeaveCreate(BaseModel):
    leave_type: Literal["casual", "sick", "earned"]
    start_date: date
    end_date: date
    reason: str = Field(min_length=5, max_length=500)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")

        if self.start_date < date.today():
            raise ValueError("Leave cannot start in the past")

        return self




class LeaveReview(BaseModel):
    status: Literal["approved", "rejected"]
    is_paid: bool | None = None

    @model_validator(mode="after")
    def validate_paid_status(self):
        if self.status == "approved" and self.is_paid is None:
            raise ValueError(
                "HR must specify whether approved leave is paid or unpaid"
            )
        return self




class LeaveResponse(BaseModel):
    id: int
    employee_id: int
    leave_type: str
    start_date: date
    end_date: date
    reason: str
    status: str
    is_paid: bool | None = None
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}

