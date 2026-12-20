from pydantic import BaseModel, Field, EmailStr
from typing import Literal

class EmployeeCreate(BaseModel):
    first_name: str = Field(min_length=2, max_length=50)
    last_name: str = Field(min_length=2, max_length=50)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=15)
    salary: float = Field(gt=0)
    department_id: int | None = Field(default=None, gt=0)


class EmployeeUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=2, max_length=50)
    last_name: str | None = Field(default=None, min_length=2, max_length=50)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=15)
    salary: float | None = Field(default=None, gt=0)
    department_id: int | None = Field(default=None, gt=0)
    action: Literal["activate", "deactivate"]

class EmployeeResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: EmailStr
    phone: str | None
    salary: float
    is_active: bool
    department_id: int | None

    model_config = {"from_attributes": True}