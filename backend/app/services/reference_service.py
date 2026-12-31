"""Lists that fill menus. Any signed-in user may read them: they hold no personal records."""

from sqlalchemy.orm import Session

from app.core.permissions import CurrentUser
from app.repositories import reference_repository


def departments(db: Session, user: CurrentUser):
    return reference_repository.departments(db)


def semesters(db: Session, user: CurrentUser):
    return reference_repository.semesters(db)


def courses(db: Session, user: CurrentUser, department_id: int | None = None):
    """Each course with the codes of its prerequisites."""
    every = reference_repository.courses(db)
    codes = {course.id: course.course_code for course in every}
    return [(course, [codes[i] for i in course.prerequisite_course_ids if i in codes])
            for course in every if department_id in (None, course.department_id)]
