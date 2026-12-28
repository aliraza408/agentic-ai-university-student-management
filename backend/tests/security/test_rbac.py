"""Ownership, assigned-course and department boundaries."""

import pytest

from app.db import models as m


def student_id(api, number):
    user = api.find(m.User, email=f"student{number:02d}@university.test")
    return api.find(m.Student, user_id=user.id).id


def course_id(api, code):
    return api.find(m.Course, course_code=code).id


def department_id(api, code):
    return api.find(m.Department, code=code).id


def status(api, account, path):
    return api.client.get(path, headers=api.login(account)).status_code


# Students 1-10 are Computer Science, 11-20 Software Engineering, 21-30 IT.
@pytest.mark.parametrize("account, number, kind, expected", [
    ("student01", 1, "results", 200),
    ("student01", 2, "results", 403),
    ("student01", 1, "fees", 200),
    ("student01", 2, "fees", 403),
    ("hod.cs", 1, "results", 200),
    ("hod.cs", 11, "results", 403),
    ("hod.cs", 1, "fees", 403),
    ("teacher1", 1, "results", 403),
    ("teacher1", 1, "fees", 403),
    ("finance", 1, "fees", 200),
    ("finance", 1, "results", 403),
    ("student01", 1, "payments", 200),
    ("student01", 2, "payments", 403),
    ("finance", 1, "payments", 200),
    ("hod.cs", 1, "payments", 403),
    ("teacher1", 1, "payments", 403),
    ("admin", 11, "results", 200),
])
def test_student_records(api, account, number, kind, expected):
    assert status(api, account, f"/students/{student_id(api, number)}/{kind}") == expected


@pytest.mark.parametrize("account, code, expected", [
    ("teacher1", "CS101", 200),
    ("teacher1", "CS102", 403),
    ("teacher1", "SE101", 403),
    ("hod.cs", "CS102", 200),
    ("hod.cs", "SE101", 403),
    ("student01", "CS101", 403),
    ("finance", "CS101", 403),
])
def test_class_lists(api, account, code, expected):
    assert status(api, account, f"/courses/{course_id(api, code)}/students") == expected


@pytest.mark.parametrize("account, code, expected", [
    ("hod.cs", "CS", 200), ("hod.cs", "SE", 403), ("teacher1", "CS", 403), ("admin", "IT", 200),
])
def test_department_lists(api, account, code, expected):
    assert status(api, account, f"/departments/{department_id(api, code)}/students") == expected


def test_missing_records_are_not_revealed(api):
    assert status(api, "student01", "/students/999999/results") == 403
    assert status(api, "admin", "/students/999999/results") == 404


def test_only_admin_manages_users(api):
    for account in ("student01", "teacher1", "hod.cs", "finance"):
        assert status(api, account, "/users") == 403
    assert status(api, "admin", "/users") == 200


def test_me_routes_use_the_token_not_a_supplied_id(api):
    mine = api.client.get("/students/me?student_id=999", headers=api.login("student01"))
    assert mine.json()["id"] == student_id(api, 1)
    assert status(api, "teacher1", "/students/me") == 403


def test_teacher_sees_own_courses(api):
    courses = api.client.get("/courses/mine", headers=api.login("teacher1")).json()
    codes = {course["course_code"] for course in courses}
    assert "CS101" in codes and "CS102" not in codes
