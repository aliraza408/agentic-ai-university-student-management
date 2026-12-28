from decimal import Decimal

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
