from datetime import date

from pydantic import BaseModel


class DepartmentOut(BaseModel):
    id: int
    name: str
    code: str
    hod_name: str | None


class SemesterOut(BaseModel):
    id: int
    name: str
    academic_year: str
    start_date: date
    end_date: date


class CourseOut(BaseModel):
    id: int
    course_code: str
    course_name: str
    department_id: int
    credit_hours: int
    semester_number: int
    prerequisites: list[str]
