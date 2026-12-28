"""Who may see whose attendance, through the API."""

import pytest

from app.db import models as m


def student_id(api, number):
    user = api.find(m.User, email=f"student{number:02d}@university.test")
    return api.find(m.Student, user_id=user.id).id


def get(api, account, path):
    return api.client.get(path, headers=api.login(account))


# Students 1-10 are Computer Science, 11-20 Software Engineering.
@pytest.mark.parametrize("account, number, expected", [
    ("student01", 1, 200), ("student01", 2, 403), ("hod.cs", 1, 200), ("hod.cs", 11, 403),
    ("admin", 11, 200), ("finance", 1, 403), ("teacher1", 1, 200), ("teacher1", 11, 403),
])
def test_attendance_access(api, account, number, expected):
    assert get(api, account, f"/students/{student_id(api, number)}/attendance").status_code == expected


def test_a_teacher_sees_only_the_courses_they_teach(api):
    mine = {c["course_code"] for c in get(api, "teacher1", "/courses/mine").json()}
    seen = get(api, "teacher1", f"/students/{student_id(api, 1)}/attendance").json()
    everything = get(api, "student01", "/students/me/attendance").json()
    assert seen and {row["course_code"] for row in seen} <= mine
    assert len(everything) > len(seen)


def test_figures_match_the_records(api):
    me = student_id(api, 1)
    for row in get(api, "student01", "/students/me/attendance").json():
        course = api.find(m.Course, course_code=row["course_code"])
        marks = [a.status for a in api.db.query(m.Attendance).filter_by(student_id=me, course_id=course.id)]
        assert row["held"] == len(marks) and row["attended"] == marks.count("present")
