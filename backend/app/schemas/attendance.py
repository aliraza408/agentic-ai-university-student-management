from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class AttendanceOut(BaseModel):
    course_code: str
    course_name: str
    semester: str
    attended: int
    absent: int
    excused: int
    held: int
    percentage: Decimal | None
    meets_minimum: bool | None
    correction_pending: bool


class AttendanceMarkIn(BaseModel):
    student_id: int
    date: date
    status: Literal["present", "absent", "excused"]


class AttendanceEntryOut(BaseModel):
    student_id: int
    course_id: int
    attendance_date: date
    status: str
