"""Who may read the lists, class attendance and totals that the screens use."""

from datetime import date

import pytest

from app.db import models as m

EVERYONE = ("student01", "teacher1", "hod.cs", "finance", "admin")


def get(api, account, path):
    return api.client.get(path, headers=api.login(account))


@pytest.mark.parametrize("path", ["/departments", "/semesters", "/courses"])
def test_lists_need_a_sign_in_but_no_particular_role(api, path):
    assert api.client.get(path).status_code == 401
    for account in EVERYONE:
        assert get(api, account, path).json()


def test_courses_name_their_prerequisites(api):
    courses = get(api, "admin", "/courses").json()
    assert len(courses) >= 10 and any(course["prerequisites"] for course in courses)
    department = courses[0]["department_id"]
    filtered = get(api, "admin", f"/courses?department_id={department}").json()
    assert {course["department_id"] for course in filtered} == {department}


@pytest.mark.parametrize("role, count, filled", [
    ("student", 30, ("student_id", "registration_number", "department_name", "current_semester")),
    ("teacher", 5, ("designation", "department_name")),
    ("hod", 1, ("department_name",)),
    ("finance_officer", 1, ()),
    ("admin", 1, ()),
])
def test_admin_lists_users_of_one_role(api, role, count, filled):
    users = get(api, "admin", f"/users?role={role}").json()
    assert len(users) == count
    assert all(user["role"] == role and all(user[name] for name in filled) for user in users)
    assert not any("password" in key for key in users[0])


def test_others_cannot_list_users_by_role(api):
    for account in ("student01", "teacher1", "hod.cs", "finance"):
        assert get(api, account, "/users?role=student").status_code == 403


def test_the_signed_in_user_learns_their_own_department(api):
    cs = api.find(m.Department, code="CS").id
    assert get(api, "hod.cs", "/auth/me").json()["department_id"] == cs
    mine = get(api, "student01", "/auth/me").json()
    assert mine["department_id"] == cs and mine["student_id"]
    assert get(api, "finance", "/auth/me").json()["department_id"] is None


def a_marked_class(api):
    student = api.find(m.Student, user_id=api.find(m.User, email="student01@university.test").id)
    course = api.find(m.Course, course_code="CS101").id
    entry = api.db.query(m.Attendance).filter_by(student_id=student.id).order_by(m.Attendance.id).first()
    return student.id, course, entry


@pytest.mark.parametrize("account, expected", [
    ("student01", 200), ("student02", 403), ("hod.cs", 200), ("admin", 200), ("finance", 403)])
def test_who_may_see_classes_one_by_one(api, account, expected):
    student_id, _, _ = a_marked_class(api)
    assert get(api, account, f"/students/{student_id}/attendance/classes").status_code == expected


def test_a_student_sees_each_of_their_own_classes(api):
    student_id, _, entry = a_marked_class(api)
    mine = get(api, "student01", "/students/me/attendance/classes").json()
    assert len(mine) == api.db.query(m.Attendance).filter_by(student_id=student_id).count()
    assert entry.id in {row["attendance_id"] for row in mine}
    one = get(api, "student01", "/students/me/attendance/classes?course_code=CS-101").json()
    assert {row["course_code"] for row in one} <= {"CS101"}


def test_a_teacher_sees_only_their_courses_in_a_students_classes(api):
    student_id, _, _ = a_marked_class(api)
    teacher = api.db.query(m.Attendance).filter_by(student_id=student_id).first().marked_by
    account = api.db.get(m.User, teacher).email.split("@")[0]
    seen = get(api, account, f"/students/{student_id}/attendance/classes").json()
    mine = {course["course_code"] for course in get(api, account, "/courses/mine").json()}
    assert seen and {row["course_code"] for row in seen} <= mine


def test_the_class_sheet_shows_each_mark_for_the_day(api):
    entry = api.db.query(m.Attendance).order_by(m.Attendance.id).first()
    account = api.db.get(m.User, entry.marked_by).email.split("@")[0]
    path = f"/courses/{entry.course_id}/attendance?date={entry.attendance_date}"
    rows = {row["student_id"]: row for row in get(api, account, path).json()}
    assert rows[entry.student_id]["status"] == entry.status
    assert get(api, account, f"/courses/{entry.course_id}/attendance?date=1999-01-01").json() == []


@pytest.mark.parametrize("account, expected", [
    ("teacher1", 200), ("hod.cs", 200), ("admin", 200), ("student01", 403), ("finance", 403)])
def test_who_may_open_a_class_sheet(api, account, expected):
    course = api.find(m.Course, course_code="CS101").id
    assert get(api, account, f"/courses/{course}/attendance?date={date.today()}").status_code == expected


def test_only_the_admin_sees_the_dashboard(api):
    for account in ("student01", "teacher1", "hod.cs", "finance"):
        assert get(api, account, "/admin/dashboard").status_code == 403
    totals = get(api, "admin", "/admin/dashboard").json()
    assert {row["role"]: row["total"] for row in totals["users"]}["student"] == 30
    assert sum(row["students"] for row in totals["students_by_department"]) == 30
    fees = totals["fees"]
    assert float(fees["billed"]) - float(fees["paid"]) == float(fees["outstanding"])
    assert totals["pending_requests"]["fee_installment"] == 1
