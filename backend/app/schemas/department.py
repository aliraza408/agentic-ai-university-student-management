from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class StudentSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    student_id: int
    registration_number: str
    full_name: str
    current_semester: int
    cgpa: Decimal | None
    credit_hours: int
    failed_courses: list[str]
    low_attendance_courses: list[str]
    pending_requests: int


class DepartmentSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    department_id: int
    student_count: int
    average_cgpa: Decimal | None
    students_with_failed_courses: int
    students_with_low_attendance: int
    pending_requests: int
    students: list[StudentSummaryOut]
