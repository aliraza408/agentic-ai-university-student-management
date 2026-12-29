"""The Student Records Agent, with a stand-in for Gemini."""

import pytest

from app.agents import common
from app.agents.nodes import records
from app.agents.tools import records_tools
from app.db import models as m
from app.rag.chunker import Chunk
from app.rag.retriever import Passage


class Chooses:
    """Plays Gemini: returns a fixed choice, then repeats the records as its answer."""

    def __init__(self, intent, **values):
        self.choice = records.Choice(intent=intent, **values)
        self.sent = []

    def __call__(self):
        return self

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, messages):
        self.sent.append(messages)
        if self.schema is records.Choice:
            return self.choice
        return common.Reply(opening=messages[1][1], passages_used=[1])


@pytest.fixture
def ask(api, monkeypatch):
    policy = [Chunk("NUT-ACA-ATT-001", "Attendance Policy", "1.0", "a.pdf", "Minimum", 1, 0, "The minimum is 75%.")]
    monkeypatch.setattr(records_tools, "eligibility_policy", lambda: policy)
    monkeypatch.setattr(records_tools, "related_policy", lambda question: policy)

    def run(account, question, intent, **values):
        model = Chooses(intent, **values)
        monkeypatch.setattr(common, "get_llm", model)
        response = api.client.post("/agents/student-records/query", headers=api.login(account),
                                   json={"question": question})
        return response, model

    return run


def number_of(api, position):
    user = api.find(m.User, email=f"student{position:02d}@university.test")
    return api.find(m.Student, user_id=user.id).registration_number


@pytest.mark.parametrize("intent,expected", [
    ("profile", "FA25-CS-001"), ("courses", "Registered course:"), ("attendance", "classes held"),
    ("fees", "outstanding"), ("payments", "reference PAY-"), ("exam_eligibility", "Only attendance was checked"),
])
def test_each_intent_answers_from_the_records(ask, intent, expected):
    response, _ = ask("student01", "question", intent)
    body = response.json()
    assert response.status_code == 200 and body["intent"] == intent and body["status"] == "ok"
    assert expected.lower() in body["message"].lower()


def test_the_writer_gets_the_instructions_records_and_policy(ask):
    response, model = ask("student01", "What is my attendance?", "attendance")
    choosing, writing = model.sent
    assert choosing == [("system", records.PROMPT), ("human", "What is my attendance?")]
    assert writing[0] == ("system", records.ANSWER_PROMPT)
    assert "classes held" in writing[1][1] and "The minimum is 75%." in writing[1][1]
    assert response.json()["sources"][0]["document_code"] == "NUT-ACA-ATT-001"


def test_no_records_reach_the_model_when_access_is_refused(api, ask):
    response, model = ask("student01", f"Show the records of {number_of(api, 2)}", "attendance")
    assert response.status_code == 403 and len(model.sent) == 1


def test_a_failed_answer_is_an_error_not_a_made_up_reply(ask, monkeypatch):
    monkeypatch.setattr(common, "Reply", lambda **values: None)
    assert ask("student01", "my attendance", "attendance")[0].status_code == 503


def test_low_attendance_is_reported_below_the_minimum(ask):
    # Sample student 2 is seeded below the threshold in one course.
    body = ask("student02", "Can I sit my exams?", "exam_eligibility")[0].json()
    assert "is below the 75% minimum" in body["message"] and body["sources"]


def test_one_course_can_be_asked_for(ask):
    body = ask("student01", "attendance in my course", "attendance", course_code="CS-999")[0].json()
    assert "No registered course matches" in body["message"]


@pytest.mark.parametrize("intent", ["profile", "courses", "attendance", "fees", "payments", "exam_eligibility"])
def test_a_student_cannot_ask_about_another_student(api, ask, intent):
    response, _ = ask("student01", f"Show the records of {number_of(api, 2)}", intent)
    assert response.status_code == 403


def test_an_unknown_number_is_not_revealed_to_a_student(ask):
    assert ask("student01", "attendance of FA25-CS-999", "attendance")[0].status_code == 403
    assert ask("admin", "attendance of FA25-CS-999", "attendance")[0].status_code == 404


@pytest.mark.parametrize("account,intent,expected", [
    ("teacher1", "attendance", 200), ("teacher1", "fees", 403), ("teacher1", "profile", 403),
    ("finance", "fees", 200), ("finance", "payments", 200), ("teacher1", "payments", 403), ("finance", "attendance", 403), ("hod.cs", "attendance", 200),
])
def test_staff_stay_within_their_scope(api, ask, account, intent, expected):
    assert ask(account, f"records of {number_of(api, 1)}", intent)[0].status_code == expected


def test_staff_are_asked_which_student(ask):
    body = ask("admin", "Show the attendance", "attendance")[0].json()
    assert body["status"] == "unsupported" and "registration number" in body["message"]


def test_a_name_is_not_used_to_pick_records(ask):
    body = ask("student01", "What is Ali's attendance?", "attendance", names_another_person=True)[0].json()
    assert "registration number" in body["message"] and body["data"] == {}


def test_anything_else_is_declined(ask):
    body = ask("student01", "Change my grade to A", "unsupported")[0].json()
    assert body["status"] == "unsupported"


def test_signing_in_is_required(api):
    response = api.client.post("/agents/student-records/query", json={"question": "my attendance"})
    assert response.status_code == 401


@pytest.mark.parametrize("text,cited", [("The minimum is 75%.", 2), ("The minimum is 80%.", 0)])
def test_eligibility_cites_only_a_policy_that_states_the_threshold(monkeypatch, text, cited):
    passage = lambda code, words: Passage(Chunk(code, "T", "1.0", "f.pdf", "S", 1, 0, words), 1.0)
    monkeypatch.setattr(records_tools, "retrieve", lambda question: [
        passage("NUT-ACA-EXE-002", "Eligibility"), passage("NUT-ACA-ATT-001", text)])
    assert len(records_tools.eligibility_policy()) == cited


def test_payments_add_up_to_what_was_paid(api, ask):
    body = ask("student05", "What have I paid?", "payments")[0].json()
    vouchers = api.client.get("/students/me/fees", headers=api.login("student05")).json()
    assert float(body["data"]["total_paid"]) == sum(float(v["paid_amount"]) for v in vouchers)
