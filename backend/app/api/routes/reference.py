"""Departments, semesters and courses."""

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.reference import CourseOut, DepartmentOut, SemesterOut
from app.services import reference_service

router = APIRouter(tags=["reference"])


@router.get("/departments", response_model=list[DepartmentOut])
def departments(user: AuthUser, db: DbSession):
    return [DepartmentOut(id=d.id, name=d.name, code=d.code, hod_name=head)
            for d, head in reference_service.departments(db, user)]


@router.get("/semesters", response_model=list[SemesterOut])
def semesters(user: AuthUser, db: DbSession):
    return [SemesterOut.model_validate(s, from_attributes=True) for s in reference_service.semesters(db, user)]


@router.get("/courses", response_model=list[CourseOut])
def courses(user: AuthUser, db: DbSession, department_id: int | None = None):
    return [CourseOut(id=c.id, course_code=c.course_code, course_name=c.course_name,
                      department_id=c.department_id, credit_hours=c.credit_hours,
                      semester_number=c.semester_number, prerequisites=needed)
            for c, needed in reference_service.courses(db, user, department_id)]
