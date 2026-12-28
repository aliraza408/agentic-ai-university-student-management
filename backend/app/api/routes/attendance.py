"""Attendance by course."""

from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.attendance import AttendanceOut
from app.services import academic_service, attendance_service

router = APIRouter(tags=["attendance"])


def _out(rows) -> list[AttendanceOut]:
    return [AttendanceOut(course_code=row.course_code, course_name=row.course_name, semester=row.semester,
                          correction_pending=row.correction_pending, **asdict(row.figures))
            for row in rows]


@router.get("/students/me/attendance", response_model=list[AttendanceOut])
def my_attendance(user: AuthUser, db: DbSession):
    return _out(attendance_service.summary(db, user, academic_service.own_student_id(db, user)))


@router.get("/students/{student_id}/attendance", response_model=list[AttendanceOut])
def attendance(student_id: int, user: AuthUser, db: DbSession):
    return _out(attendance_service.summary(db, user, student_id))
