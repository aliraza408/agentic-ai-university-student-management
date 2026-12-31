from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

REQUIRED_BY_ROLE = {
    "student": ("department_id", "registration_number", "admission_year", "current_semester"),
    "teacher": ("department_id", "designation"),
    "hod": ("department_id",),
}


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    is_active: bool = True


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    role: Literal["student", "teacher", "hod", "finance_officer", "admin"]
    department_id: int | None = None
    registration_number: str | None = Field(None, max_length=30)
    admission_year: int | None = Field(None, ge=2000, le=2100)
    current_semester: int | None = Field(None, ge=1, le=12)
    designation: str | None = Field(None, max_length=80)

    @model_validator(mode="after")
    def check_role_fields(self):
        missing = [f for f in REQUIRED_BY_ROLE.get(self.role, ()) if getattr(self, f) is None]
        if missing:
            raise ValueError(f"role '{self.role}' also needs: {', '.join(missing)}")
        return self


class UserStatusUpdate(BaseModel):
    is_active: bool


class MeOut(UserOut):
    student_id: int | None = None
    department_id: int | None = None
    department_name: str | None = None


class UserDetailOut(MeOut):
    registration_number: str | None = None
    admission_year: int | None = None
    current_semester: int | None = None
    designation: str | None = None
