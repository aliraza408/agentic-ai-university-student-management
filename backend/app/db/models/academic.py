"""Semesters, courses, teaching assignments, enrollments, results and attendance."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Integer, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base, foreign_key, one_of, timestamp


class Semester(Base):
    __tablename__ = "semesters"
    __table_args__ = (CheckConstraint("end_date > start_date", name="dates_ordered"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    academic_year: Mapped[str] = mapped_column(String(9))
    start_date: Mapped[date]
    end_date: Mapped[date]


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("credit_hours > 0", name="credit_hours_positive"),
        CheckConstraint("semester_number > 0", name="semester_number_positive"),
        CheckConstraint("NOT (id = ANY (prerequisite_course_ids))", name="not_own_prerequisite"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_code: Mapped[str] = mapped_column(String(20), unique=True)
    course_name: Mapped[str] = mapped_column(String(150))
    department_id: Mapped[int] = foreign_key("departments.id", index=True)
    credit_hours: Mapped[int]
    semester_number: Mapped[int]
    # No foreign key is possible inside an array; the application validates each ID.
    prerequisite_course_ids: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), server_default=text("'{}'")
    )


class TeacherCourse(Base):
    __tablename__ = "teacher_courses"
    __table_args__ = (UniqueConstraint("teacher_id", "course_id", "semester_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = foreign_key("teachers.id")
    course_id: Mapped[int] = foreign_key("courses.id", index=True)
    semester_id: Mapped[int] = foreign_key("semesters.id")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "semester_id"),
        one_of("status", "registered", "completed", "withdrawn", "incomplete"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = foreign_key("students.id")
    course_id: Mapped[int] = foreign_key("courses.id", index=True)
    semester_id: Mapped[int] = foreign_key("semesters.id")
    status: Mapped[str] = mapped_column(String(20), server_default="registered")
    enrolled_at: Mapped[datetime] = timestamp()


class Result(Base):
    __tablename__ = "results"
    __table_args__ = (
        one_of("result_status", "pass", "fail", "incomplete"),
        CheckConstraint("total_marks > 0", name="total_marks_positive"),
        CheckConstraint("obtained_marks BETWEEN 0 AND total_marks", name="obtained_marks_in_range"),
        CheckConstraint("grade_points >= 0", name="grade_points_not_negative"),
        CheckConstraint(
            "result_status = 'incomplete' OR (total_marks IS NOT NULL AND "
            "obtained_marks IS NOT NULL AND grade IS NOT NULL AND grade_points IS NOT NULL)",
            name="graded_has_marks",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = foreign_key("enrollments.id", unique=True)
    total_marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    obtained_marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    grade: Mapped[str | None] = mapped_column(String(3))
    grade_points: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    result_status: Mapped[str] = mapped_column(String(20))


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "attendance_date"),
        one_of("status", "present", "absent", "excused"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = foreign_key("students.id")
    course_id: Mapped[int] = foreign_key("courses.id", index=True)
    semester_id: Mapped[int] = foreign_key("semesters.id")
    attendance_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(10))
    marked_by: Mapped[int] = foreign_key("users.id")
    updated_at: Mapped[datetime] = timestamp(onupdate=text("now()"))
