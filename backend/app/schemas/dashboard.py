from decimal import Decimal

from pydantic import BaseModel


class RoleCount(BaseModel):
    role: str
    total: int
    active: int


class DepartmentCount(BaseModel):
    department: str
    students: int


class FeeTotals(BaseModel):
    billed: Decimal
    paid: Decimal
    outstanding: Decimal
    overdue: Decimal


class AdminDashboardOut(BaseModel):
    users: list[RoleCount]
    departments: int
    courses: int
    students_by_department: list[DepartmentCount]
    pending_requests: dict[str, int]
    fees: FeeTotals
