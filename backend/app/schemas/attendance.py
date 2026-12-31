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


class ClassEntryOut(BaseModel):
    attendance_id: int
    course_id: int
    course_code: str
    semester: str
    attendance_date: date
    status: str
    corrected: bool
    correction_pending: bool


class SheetRowOut(BaseModel):
    student_id: int
    registration_number: str
    full_name: str
    status: str | None
    corrected: bool
