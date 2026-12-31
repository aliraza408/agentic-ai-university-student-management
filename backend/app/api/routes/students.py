"""Student profiles. The /me routes come first so "me" is not read as an ID."""

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.department import DepartmentSummaryOut
from app.schemas.student import StudentOut
from app.services import academic_service, department_service

router = APIRouter(tags=["students"])


def student_out(student, full_name: str) -> StudentOut:
    return StudentOut(id=student.id, full_name=full_name, registration_number=student.registration_number,
                      department_id=student.department_id, admission_year=student.admission_year,
                      current_semester=student.current_semester)


@router.get("/students/me", response_model=StudentOut)
def my_profile(user: AuthUser, db: DbSession):
    return student_out(*academic_service.profile(db, user, academic_service.own_student_id(db, user)))


@router.get("/students/{student_id}", response_model=StudentOut)
def profile(student_id: int, user: AuthUser, db: DbSession):
    return student_out(*academic_service.profile(db, user, student_id))


@router.get("/departments/{department_id}/students", response_model=list[StudentOut])
def department_students(department_id: int, user: AuthUser, db: DbSession):
    return [student_out(*row) for row in academic_service.department_students(db, user, department_id)]


@router.get("/departments/{department_id}/academic-summary", response_model=DepartmentSummaryOut)
def department_summary(department_id: int, user: AuthUser, db: DbSession):
    return department_service.academic_summary(db, user, department_id)
