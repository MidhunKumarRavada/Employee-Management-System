
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


ProjectStatus = Literal[
    "planned",
    "active",
    "on_hold",
    "completed",
    "cancelled"
]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = None
    start_date: date
    end_date: date | None = None
    manager_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    manager_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("End date cannot be before start date")
        return self


class ProjectStatusUpdate(BaseModel):
    status: ProjectStatus


class ProjectAssignmentCreate(BaseModel):
    employee_id: int = Field(gt=0)
    role: str = Field(default="member", min_length=2, max_length=50)


class ProjectAssignmentResponse(BaseModel):
    id: int
    project_id: int
    employee_id: int
    role: str
    assigned_at: datetime

    model_config = {"from_attributes": True}


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str | None
    start_date: date
    end_date: date | None
    status: ProjectStatus
    manager_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}
