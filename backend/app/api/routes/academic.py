"""Results, assigned courses and class lists."""

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.api.routes.students import student_out
from app.schemas.academic import AssignedCourseOut, ResultOut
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
