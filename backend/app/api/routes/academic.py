"""Results, GPA, prerequisites, assigned courses and class lists."""

from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.api.routes.students import student_out
from app.schemas.academic import AssignedCourseOut, GpaOut, PrerequisiteCheckOut, ResultOut, SemesterGpaOut
from app.schemas.student import StudentOut
from app.services import academic_service

router = APIRouter(tags=["academic"])


def _results(rows) -> list[ResultOut]:
    return [ResultOut(semester=semester, course_code=course.course_code, course_name=course.course_name,
                      credit_hours=course.credit_hours, enrollment_status=status,
                      obtained_marks=result and result.obtained_marks, total_marks=result and result.total_marks,
                      grade=result and result.grade, grade_points=result and result.grade_points)
            for semester, course, status, result in rows]


@router.get("/students/me/results", response_model=list[ResultOut])
def my_results(user: AuthUser, db: DbSession):
    return _results(academic_service.results(db, user, academic_service.own_student_id(db, user)))


@router.get("/students/{student_id}/results", response_model=list[ResultOut])
def results(student_id: int, user: AuthUser, db: DbSession):
    return _results(academic_service.results(db, user, student_id))


@router.get("/courses/mine", response_model=list[AssignedCourseOut])
def my_courses(user: AuthUser, db: DbSession):
    return [AssignedCourseOut(course_id=c.id, course_code=c.course_code, course_name=c.course_name, semester=s)
            for c, s in academic_service.assigned_courses(db, user)]


@router.get("/courses/{course_id}/students", response_model=list[StudentOut])
def course_students(course_id: int, user: AuthUser, db: DbSession):
    return [student_out(*row) for row in academic_service.course_students(db, user, course_id)]


def _gpa(summary) -> GpaOut:
    return GpaOut(semesters=[SemesterGpaOut(semester=name, gpa=value) for name, value in summary.semesters],
                  cgpa=summary.cgpa, credit_hours=summary.credit_hours)


@router.get("/students/me/gpa", response_model=GpaOut)
def my_gpa(user: AuthUser, db: DbSession):
    return _gpa(academic_service.gpa_summary(db, user, academic_service.own_student_id(db, user)))


@router.get("/students/{student_id}/gpa", response_model=GpaOut)
def student_gpa(student_id: int, user: AuthUser, db: DbSession):
    return _gpa(academic_service.gpa_summary(db, user, student_id))


@router.get("/students/me/prerequisites/{course_code}", response_model=PrerequisiteCheckOut)
def my_prerequisites(course_code: str, user: AuthUser, db: DbSession):
    student_id = academic_service.own_student_id(db, user)
    return asdict(academic_service.prerequisite_check(db, user, student_id, course_code))


@router.get("/students/{student_id}/prerequisites/{course_code}", response_model=PrerequisiteCheckOut)
def prerequisites(student_id: int, course_code: str, user: AuthUser, db: DbSession):
    return asdict(academic_service.prerequisite_check(db, user, student_id, course_code))
