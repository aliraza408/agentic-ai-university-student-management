"""Which screens each role gets, grouped as they appear in the sidebar.

The menu only hides what a role cannot use; the backend is what refuses access.
"""

from dataclasses import dataclass
from functools import partial
from typing import Callable

from views import admin, finance, hod, shared, student, teacher


@dataclass(frozen=True)
class Screen:
    path: str
    title: str
    icon: str
    view: Callable[[], None]


def _screen(path: str, title: str, icon: str, view) -> Screen:
    return Screen(path, title, f":material/{icon}:", view)


def _users(role: str, path: str, title: str, icon: str) -> Screen:
    view = partial(admin.users, role)
    view.__name__ = path.replace("-", "_")
    return _screen(path, title, icon, view)


def sections(role: str) -> dict[str, list[Screen]]:
    dashboard = {"student": student, "teacher": teacher, "hod": hod, "finance_officer": finance,
                 "admin": admin}[role].dashboard
    home = {"": [_screen("dashboard", "Dashboard", "dashboard", dashboard)]}
    tools = [_screen("assistant", "AI Assistant", "smart_toy", shared.assistant),
             _screen("policies", "Policy Search", "policy", shared.policy_search),
             _screen("profile", "My Profile", "account_circle", shared.profile)]
    by_role = {
        "student": {
            "Studies": [_screen("results", "Results & GPA", "school", student.results),
                        _screen("courses", "Courses & Prerequisites", "menu_book", student.courses),
                        _screen("attendance", "Attendance", "event_available", student.attendance)],
            "Services": [_screen("fees", "Fees & Payments", "payments", student.fees),
                         _screen("requests", "My Requests", "assignment", student.requests)]},
        "teacher": {
            "Teaching": [_screen("my-courses", "My Courses", "menu_book", teacher.courses),
                         _screen("mark-attendance", "Mark Attendance", "fact_check", teacher.mark),
                         _screen("corrections", "Correction Requests", "rule", teacher.corrections)]},
        "hod": {
            "Department": [_screen("students", "Students", "groups", hod.students),
                           _screen("corrected-attendance", "Corrected Attendance", "edit_calendar", hod.corrected)],
            "Requests": [_screen("corrections", "Attendance Corrections", "rule", hod.corrections),
                         _screen("exceptions", "Prerequisite Exceptions", "lock_open", hod.exceptions)]},
        "finance_officer": {
            "Finance": [_screen("vouchers", "Fee Vouchers", "receipt_long", finance.vouchers),
                        _screen("accounts", "Student Fee Account", "account_balance_wallet", finance.accounts),
                        _screen("installments", "Installment Requests", "calendar_month", finance.installments)]},
        "admin": {
            "Users": [_users("student", "users-students", "Students", "school"),
                      _users("teacher", "users-teachers", "Teachers", "co_present"),
                      _users("hod", "users-hod", "HOD", "supervisor_account"),
                      _users("finance_officer", "users-finance", "Finance Officers", "account_balance"),
                      _users("admin", "users-admins", "Admins", "admin_panel_settings")],
            "Academics": [_screen("departments", "Departments", "apartment", admin.departments),
                          _screen("student-records", "Student Records", "badge", admin.student_records),
                          _screen("mark-attendance", "Attendance", "fact_check", admin.attendance)],
            "Finance": [_screen("vouchers", "Fee Vouchers", "receipt_long", finance.vouchers),
                        _screen("accounts", "Student Fee Accounts", "account_balance_wallet", finance.accounts)],
            "Requests": [_screen("corrections", "Attendance Corrections", "rule", admin.corrections),
                         _screen("installments", "Installments", "calendar_month", finance.installments),
                         _screen("exceptions", "Prerequisite Exceptions", "lock_open", admin.exceptions)],
            "System": [_screen("policy-documents", "Policy Documents", "folder_managed", admin.policy_documents)]},
    }
    return home | by_role[role] | {"Tools": tools}
