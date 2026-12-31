"""Queries for courses, teaching assignments and results."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def get_course(db: Session, course_id: int) -> m.Course | None:
    return db.get(m.Course, course_id)


def _assignments(user_id: int):
    return (select(m.TeacherCourse).join(m.Teacher, m.Teacher.id == m.TeacherCourse.teacher_id)
            .where(m.Teacher.user_id == user_id))


def assigned_semester_ids(db: Session, user_id: int, course_id: int) -> list[int]:
    query = _assignments(user_id).where(m.TeacherCourse.course_id == course_id)
    return [row.semester_id for row in db.scalars(query)]


def is_assigned(db: Session, user_id: int, course_id: int) -> bool:
    return bool(assigned_semester_ids(db, user_id, course_id))


def assignments_for_student(db: Session, user_id: int, student_id: int) -> set[tuple[int, int]]:
    """The (course, semester) pairs this teacher teaches that the student is enrolled in."""
    query = (_assignments(user_id)
             .join(m.Enrollment, (m.Enrollment.course_id == m.TeacherCourse.course_id)
                   & (m.Enrollment.semester_id == m.TeacherCourse.semester_id))
             .where(m.Enrollment.student_id == student_id, m.Enrollment.status != "withdrawn"))
    return {(row.course_id, row.semester_id) for row in db.scalars(query)}


def enrolled_semester_ids(db: Session, student_id: int, course_id: int) -> set[int]:
    query = select(m.Enrollment.semester_id).where(
        m.Enrollment.student_id == student_id, m.Enrollment.course_id == course_id,
        m.Enrollment.status != "withdrawn")
    return set(db.scalars(query))


def assigned_courses(db: Session, user_id: int) -> list[tuple[m.Course, str]]:
    query = (select(m.Course, m.Semester.name)
             .join(m.TeacherCourse, m.TeacherCourse.course_id == m.Course.id)
             .join(m.Teacher, m.Teacher.id == m.TeacherCourse.teacher_id)
             .join(m.Semester, m.Semester.id == m.TeacherCourse.semester_id)
             .where(m.Teacher.user_id == user_id)
             .order_by(m.Semester.start_date, m.Course.course_code))
    return list(db.execute(query))


def results_for_student(db: Session, student_id: int):
    """One row per enrollment, with its result when there is one."""
    query = (select(m.Semester.name, m.Course, m.Enrollment.status, m.Result)
             .join(m.Enrollment, m.Enrollment.semester_id == m.Semester.id)
             .join(m.Course, m.Course.id == m.Enrollment.course_id)
             .outerjoin(m.Result, m.Result.enrollment_id == m.Enrollment.id)
             .where(m.Enrollment.student_id == student_id)
             .order_by(m.Semester.start_date, m.Course.course_code))
    return list(db.execute(query))


def get_course_by_code(db: Session, course_code: str) -> m.Course | None:
    return db.scalar(select(m.Course).where(func.upper(m.Course.course_code) == course_code.upper()))


def courses_by_id(db: Session, course_ids: list[int]) -> list[m.Course]:
    query = select(m.Course).where(m.Course.id.in_(course_ids)).order_by(m.Course.course_code)
    return list(db.scalars(query))


def has_approved_exception(db: Session, student_id: int, course_id: int) -> bool:
    query = select(m.Request.id).where(
        m.Request.student_id == student_id, m.Request.course_id == course_id,
        m.Request.request_type == "prerequisite_exception", m.Request.status == "approved")
    return db.scalar(query.limit(1)) is not None
