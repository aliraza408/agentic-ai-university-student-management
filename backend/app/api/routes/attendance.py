"""Attendance by course."""

from dataclasses import asdict
from datetime import date

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.attendance import (AttendanceEntryOut, AttendanceMarkIn, AttendanceOut,
                                    ClassEntryOut, SheetRowOut)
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


@router.put("/courses/{course_id}/attendance", response_model=AttendanceEntryOut)
def mark(course_id: int, body: AttendanceMarkIn, user: AuthUser, db: DbSession):
    entry = attendance_service.mark(db, user, course_id, body.student_id, body.date, body.status)
    return AttendanceEntryOut(student_id=entry.student_id, course_id=entry.course_id,
                              attendance_date=entry.attendance_date, status=entry.status)


@router.get("/students/me/attendance/classes", response_model=list[ClassEntryOut])
def my_classes(user: AuthUser, db: DbSession, course_code: str | None = None):
    student_id = academic_service.own_student_id(db, user)
    return [asdict(row) for row in attendance_service.classes(db, user, student_id, course_code)]


@router.get("/students/{student_id}/attendance/classes", response_model=list[ClassEntryOut])
def classes(student_id: int, user: AuthUser, db: DbSession, course_code: str | None = None):
    return [asdict(row) for row in attendance_service.classes(db, user, student_id, course_code)]


@router.get("/courses/{course_id}/attendance", response_model=list[SheetRowOut])
def sheet(course_id: int, date: date, user: AuthUser, db: DbSession):
    return [asdict(row) for row in attendance_service.sheet(db, user, course_id, date)]
