"""The department summary stays inside the head's own department."""

import pytest

from app.db import models as m


def _summary(api, account, code):
    department = api.find(m.Department, code=code).id
    return api.client.get(f"/departments/{department}/academic-summary", headers=api.login(account))


@pytest.mark.parametrize("account, code, expected", [
    ("hod.cs", "CS", 200), ("hod.cs", "SE", 403), ("admin", "IT", 200),
    ("teacher1", "CS", 403), ("student01", "CS", 403), ("finance", "CS", 403)])
def test_who_may_see_it(api, account, code, expected):
    assert _summary(api, account, code).status_code == expected


def test_figures_match_each_students_records(api):
    body = _summary(api, "hod.cs", "CS").json()
    assert body["student_count"] == 10 == len(body["students"])
    first = body["students"][0]
    gpa = api.client.get(f"/students/{first['student_id']}/gpa", headers=api.login("hod.cs")).json()
    assert first["cgpa"] == gpa["cgpa"]
    assert body["students_with_low_attendance"] == sum(
        bool(s["low_attendance_courses"]) for s in body["students"]) > 0
    assert body["students_with_failed_courses"] > 0
    assert not any("fee" in key for key in first)
