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
