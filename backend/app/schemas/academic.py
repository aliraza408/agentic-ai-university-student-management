from decimal import Decimal

from pydantic import BaseModel


class AssignedCourseOut(BaseModel):
    course_id: int
    course_code: str
    course_name: str
    semester: str


class ResultOut(BaseModel):
    semester: str
    course_code: str
    course_name: str
    credit_hours: int
    enrollment_status: str
    obtained_marks: Decimal | None
    total_marks: Decimal | None
    grade: str | None
    grade_points: Decimal | None


class SemesterGpaOut(BaseModel):
    semester: str
    gpa: Decimal


class GpaOut(BaseModel):
    semesters: list[SemesterGpaOut]
    cgpa: Decimal | None
    credit_hours: int


class PrerequisiteOut(BaseModel):
    course_code: str
    course_name: str
    passed: bool


class PrerequisiteCheckOut(BaseModel):
    course_code: str
    course_name: str
    required: list[PrerequisiteOut]
    approved_exception: bool
    met: bool
    enrollment: str | None
