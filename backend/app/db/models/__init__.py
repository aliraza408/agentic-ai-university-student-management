"""Import every model so that Base.metadata is complete."""

from app.db.models.academic import Attendance, Course, Enrollment, Result, Semester, TeacherCourse
from app.db.models.audit import AuditLog
from app.db.models.base import Base
from app.db.models.chat import ChatSession
from app.db.models.fee import FeeVoucher, Payment
from app.db.models.request import Approval, Request
from app.db.models.user import Department, Role, Student, Teacher, User

__all__ = [
    "Approval", "Attendance", "AuditLog", "Base", "ChatSession", "Course", "Department",
    "Enrollment", "FeeVoucher", "Payment", "Request", "Result", "Role", "Semester",
    "Student", "Teacher", "TeacherCourse", "User",
]
