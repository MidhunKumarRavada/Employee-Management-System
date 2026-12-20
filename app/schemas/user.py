from typing import Literal
from pydantic import BaseModel, Field, EmailStr, model_validator

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: EmailStr
    role: str
    is_active: bool
    employee_id: int | None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"



class UserProvision(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["hr", "employee"] = "employee"
    employee_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_employee_id(self):

        if self.role == "employee" and self.employee_id is None:
            raise ValueError(
                "Employee accounts must be linked to an employee record"
            )

        if self.role == "hr" and self.employee_id is not None:
            raise ValueError(
                "HR accounts cannot be linked to employee records"
            )

        return self
