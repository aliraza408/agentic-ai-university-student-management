"""GPA, prerequisites and the Academic Agent, with a stand-in for Gemini."""

from decimal import ROUND_HALF_UP, Decimal

import pytest

from app.agents import common
from app.agents.nodes import academic
from app.agents.tools import academic_tools
from app.db import models as m
from app.rag.chunker import Chunk


class Chooses:
    """Plays Gemini: returns a fixed choice, then repeats the records as its answer."""

    def __init__(self, intent, **values):
        self.choice = academic.Choice(intent=intent, **values)
        self.sent = []

    def __call__(self):
        return self

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, messages):
        self.sent.append(messages)
        if self.schema is academic.Choice:
            return self.choice
        return common.Reply(opening=messages[1][1])


@pytest.fixture
def ask(api, monkeypatch):
    monkeypatch.setattr(academic_tools, "related_policy", lambda question: [])

    def run(account, question, intent, **values):
        model = Chooses(intent, **values)
        monkeypatch.setattr(common, "get_llm", model)
        response = api.client.post("/agents/academic/query", headers=api.login(account),
                                   json={"question": question})
        return response, model

    return run


def student(api, position):
    user = api.find(m.User, email=f"student{position:02d}@university.test")
    return api.find(m.Student, user_id=user.id)


def get(api, account, path):
    return api.client.get(path, headers=api.login(account))


def blocked_course(api):
    """Sample student 4 failed a course, which a current-semester course requires."""
    me = student(api, 4)
    request = api.find(m.Request, student_id=me.id, request_type="prerequisite_exception")
    return request, api.db.get(m.Course, request.course_id)


def test_cgpa_matches_the_results(api):
    rows = [r for r in get(api, "student01", "/students/me/results").json() if r["grade"]]
    hours = sum(r["credit_hours"] for r in rows)
    expected = sum(Decimal(r["grade_points"]) * r["credit_hours"] for r in rows) / hours
    body = get(api, "student01", "/students/me/gpa").json()
    assert Decimal(body["cgpa"]) == expected.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert body["credit_hours"] == hours and len(body["semesters"]) == 2


def test_a_failed_prerequisite_blocks_the_course(api):
    _, course = blocked_course(api)
    body = get(api, "student04", f"/students/me/prerequisites/{course.course_code}").json()
    assert body["met"] is False and not body["required"][0]["passed"]


def test_only_an_approved_exception_opens_it(api):
    request, course = blocked_course(api)
    path = f"/students/me/prerequisites/{course.course_code}"
    assert request.status == "pending" and get(api, "student04", path).json()["met"] is False
    request.status = "approved"
    api.db.commit()
    body = get(api, "student04", path).json()
    assert body["met"] is True and body["approved_exception"] is True


def test_an_unknown_course_is_not_found(api):
    assert get(api, "student01", "/students/me/prerequisites/XX999").status_code == 404


# Students 1-10 are Computer Science, 11-20 Software Engineering.
@pytest.mark.parametrize("account,number,expected", [
    ("student01", 1, 200), ("student01", 2, 403), ("hod.cs", 1, 200), ("hod.cs", 11, 403),
    ("admin", 11, 200), ("teacher1", 1, 403), ("finance", 1, 403),
])
@pytest.mark.parametrize("record", ["gpa", "prerequisites/CS101"])
def test_who_may_see_gpa_and_prerequisites(api, record, account, number, expected):
    assert get(api, account, f"/students/{student(api, number).id}/{record}").status_code == expected


@pytest.mark.parametrize("intent,values,expected", [
    ("courses", {}, "Registered course:"), ("results", {}, "grade points"),
    ("gpa", {}, "CGPA:"), ("prerequisite", {"course_code": "CS101"}, "no prerequisite"),
])
def test_each_intent_reads_the_records(ask, intent, values, expected):
    response, model = ask("student01", "question", intent, **values)
    body = response.json()
    assert response.status_code == 200 and body["agent"] == "academic" and body["intent"] == intent
    assert expected in body["message"]
    assert model.sent[0] == [("system", academic.PROMPT), ("human", "question")]
    assert model.sent[1][0] == ("system", academic.ANSWER_PROMPT)


def test_a_prerequisite_question_needs_a_course_code(ask):
    body = ask("student01", "Can I take the next course?", "prerequisite")[0].json()
    assert body["status"] == "unsupported" and "course code" in body["message"]


@pytest.mark.parametrize("account", ["student01", "teacher1", "finance"])
def test_no_records_reach_the_model_when_access_is_refused(api, ask, account):
    number = student(api, 2).registration_number
    response, model = ask(account, f"results of {number}", "results")
    assert response.status_code == 403 and len(model.sent) == 1


def test_anything_else_is_declined(ask):
    assert ask("student01", "What are my fees?", "unsupported")[0].json()["status"] == "unsupported"


def test_sample_tables_and_standing_rules_are_kept_from_the_writer(monkeypatch):
    chunk = lambda code, section: Chunk(code, "T", "1.0", "f.pdf", section, 1, 0, "text")
    kept = chunk("NUT-ACA-GRD-007", "GPA and CGPA")
    monkeypatch.setattr(academic_tools.common_tools, "related_policy", lambda question: [
        kept, chunk("NUT-ACA-PRE-006", "Prerequisite map (sample)"), chunk("NUT-ACA-PRO-009", "Chart")])
    assert academic_tools.related_policy("question") == [kept]
