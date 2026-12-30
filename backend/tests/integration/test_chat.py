"""The Supervisor and chat: routing, handoffs, memory, confirmation and privacy."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.agents import common
from app.agents.nodes import academic, records, request, supervisor
from app.db import models as m
from app.services import knowledge_service


class Gemini:
    """Plays Gemini: returns what each test scripts, and remembers what the Supervisor was shown."""

    def __init__(self):
        self.choices, self.seen, self.plans = {}, [], []

    def __call__(self):
        return self

    def with_structured_output(self, schema):
        return Structured(self, schema)


class Structured:
    def __init__(self, gemini, schema):
        self.gemini, self.schema = gemini, schema

    def invoke(self, messages):
        text = messages[1][1]
        if self.schema is supervisor.Plan:
            self.gemini.seen.append(text)
            return self.gemini.plans.pop(0)
        if self.schema is supervisor.Combined:
            return supervisor.Combined(message="COMBINED " + text)
        if self.schema is common.Reply:
            return common.Reply(opening=text)
        return self.gemini.choices[self.schema]


@pytest.fixture
def gemini(monkeypatch):
    model = Gemini()
    monkeypatch.setattr(common, "get_llm", model)
    monkeypatch.setattr(knowledge_service, "query", lambda question: None)
    monkeypatch.setattr("app.agents.tools.common_tools.retrieve", lambda question: [])
    return model


def plan(*steps, otherwise="clarify"):
    return supervisor.Plan(steps=[supervisor.Step(agent=a, question=q) for a, q in steps], otherwise=otherwise)


def new_chat(api, account):
    return api.client.post("/chat/sessions", headers=api.login(account)).json()["id"]


def say(api, account, chat, message):
    return api.client.post(f"/chat/sessions/{chat}/messages", headers=api.login(account),
                           json={"message": message})


def agents(response):
    return [step["agent"] for step in response.json()["handoffs"]]


def installment_choice(api, gemini, number=8):
    user = api.find(m.User, email=f"student{number:02d}@university.test")
    student = api.find(m.Student, user_id=user.id)
    voucher = api.db.scalars(select(m.FeeVoucher).where(m.FeeVoucher.student_id == student.id)
                             .order_by(m.FeeVoucher.due_date.desc())).first()
    voucher.due_date = date.today() + timedelta(days=30)
    api.db.commit()
    gemini.choices[request.Choice] = request.Choice(intent="fee_installment", installments=2)
    return student


def pending(api, student):
    return api.db.scalar(select(func.count()).select_from(m.Request).where(
        m.Request.student_id == student.id, m.Request.status == "pending"))


ASK = "Let me pay in 2 installments"


def test_a_question_needing_two_agents_is_handed_to_both_and_combined(api, gemini):
    gemini.choices[academic.Choice] = academic.Choice(intent="gpa")
    gemini.choices[records.Choice] = records.Choice(intent="fees")
    gemini.plans = [plan(("academic", "What is my CGPA?"), ("student_records", "What fee do I owe?"))]
    response = say(api, "student01", new_chat(api, "student01"), "CGPA and fee?")
    assert agents(response) == ["academic", "student_records"]
    assert response.json()["message"].startswith("COMBINED") and response.json()["status"] == "ok"


@pytest.mark.parametrize("otherwise,words", [("clarify", "What would you like"), ("out_of_scope", "cannot help")])
def test_a_message_no_agent_handles(api, gemini, otherwise, words):
    gemini.plans = [plan(otherwise=otherwise)]
    response = say(api, "student01", new_chat(api, "student01"), "hmm")
    assert agents(response) == [] and words in response.json()["message"]


def test_a_policy_question_without_an_answer_refers_to_staff(api, gemini):
    gemini.plans = [plan(("knowledge", "Can I keep a pet?"))]
    response = say(api, "finance", new_chat(api, "finance"), "Can I keep a pet?")
    assert response.json()["message"] == knowledge_service.NOT_FOUND_MESSAGE


def test_the_chat_remembers_earlier_messages_and_names_itself(api, gemini):
    gemini.plans = [plan(), plan()]
    chat = new_chat(api, "student01")
    say(api, "student01", chat, "About CS301")
    say(api, "student01", chat, "What about it?")
    assert "user: About CS301" in gemini.seen[1]
    history = api.client.get(f"/chat/sessions/{chat}/messages", headers=api.login("student01")).json()
    assert [turn["role"] for turn in history] == ["user", "assistant"] * 2
    listed = api.client.get("/chat/sessions", headers=api.login("student01")).json()
    assert [row["title"] for row in listed if row["id"] == chat] == ["About CS301"]


@pytest.mark.parametrize("account", ["student02", "admin", "hod.cs"])
def test_nobody_else_can_read_or_use_a_chat(api, gemini, account):
    chat = new_chat(api, "student01")
    path = f"/chat/sessions/{chat}/messages"
    assert api.client.get(path, headers=api.login(account)).status_code == 403
    assert say(api, account, chat, "hello").status_code == 403


def test_another_students_records_are_refused_inside_the_chat(api, gemini):
    other = api.find(m.Student, user_id=api.find(m.User, email="student02@university.test").id)
    gemini.choices[records.Choice] = records.Choice(intent="attendance")
    gemini.plans = [plan(("student_records", f"Attendance of {other.registration_number}"))]
    response = say(api, "student01", new_chat(api, "student01"), "Show their attendance")
    assert response.json()["message"] == "You do not have permission to see that."


def test_a_request_is_confirmed_in_the_same_chat_only(api, gemini):
    student = installment_choice(api, gemini)
    gemini.plans = [plan(("request_management", ASK))]
    chat, other = new_chat(api, "student08"), new_chat(api, "student08")
    asked = say(api, "student08", chat, ASK).json()
    assert asked["status"] == "needs_confirmation" and pending(api, student) == 0
    assert "nothing waiting" in say(api, "student08", other, "yes").json()["message"]
    done = say(api, "student08", chat, "Yes.").json()
    assert done["requires_human_review"] and pending(api, student) == 1


def test_changing_the_subject_drops_the_unconfirmed_request(api, gemini):
    student = installment_choice(api, gemini)
    gemini.plans = [plan(("request_management", ASK)), plan()]
    chat = new_chat(api, "student08")
    say(api, "student08", chat, ASK)
    say(api, "student08", chat, "Actually, something else")
    assert "nothing waiting" in say(api, "student08", chat, "yes").json()["message"]
    assert pending(api, student) == 0


def test_the_model_cannot_confirm_for_the_student(api, gemini):
    student = installment_choice(api, gemini)
    gemini.plans = [plan(("request_management", ASK)), plan(("request_management", "yes"))]
    chat = new_chat(api, "student08")
    say(api, "student08", chat, ASK)
    assert agents(say(api, "student08", chat, "hmm, maybe")) == []
    assert pending(api, student) == 0


def test_a_missing_detail_is_asked_for_as_a_question(api, gemini):
    gemini.choices[request.Choice] = request.Choice(intent="attendance_correction")
    gemini.plans = [plan(("request_management", "Correct my attendance"))]
    response = say(api, "student01", new_chat(api, "student01"), "Correct my attendance")
    assert response.json()["message"].startswith("Which course code")
