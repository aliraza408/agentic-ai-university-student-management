"""Submitting and deciding requests, attendance marking and the Request Management Agent."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.agents import common
from app.agents.checkpointer import open_checkpointer
from app.agents.graphs import approval_graph
from app.agents.nodes import request as agent
from app.core.exceptions import RuleError
from app.db import models as m
from app.services import request_service


def student(api, number):
    user = api.find(m.User, email=f"student{number:02d}@university.test")
    return api.find(m.Student, user_id=user.id)


def post(api, account, path, body):
    return api.client.post(path, headers=api.login(account), json=body)


def pending(api, number, request_type):
    return api.db.scalar(select(func.count()).select_from(m.Request).where(
        m.Request.student_id == student(api, number).id, m.Request.request_type == request_type,
        m.Request.status == "pending"))


def account_of(api, user_id):
    return api.db.get(m.User, user_id).email.split("@")[0]


def a_class(api, number=1, status="present"):
    """A recorded class in a current course, and the teacher of that course."""
    me = student(api, number)
    entry = api.db.scalars(select(m.Attendance).where(
        m.Attendance.student_id == me.id, m.Attendance.status == status)
        .order_by(m.Attendance.attendance_date.desc())).first()
    assignment = api.find(m.TeacherCourse, course_id=entry.course_id, semester_id=entry.semester_id)
    teacher = account_of(api, api.db.get(m.Teacher, assignment.teacher_id).user_id)
    return me, entry, api.db.get(m.Course, entry.course_id), teacher


def mark(api, account, me, entry, status, day=None):
    return api.client.put(f"/courses/{entry.course_id}/attendance", headers=api.login(account),
                          json={"student_id": me.id, "date": str(day or entry.attendance_date), "status": status})


def marked_absent(api):
    """The teacher marks a class absent, which starts the period for correcting it."""
    me, entry, course, teacher = a_class(api)
    assert mark(api, teacher, me, entry, "absent").status_code == 200
    body = {"course_code": course.course_code, "date": str(entry.attendance_date), "reason": "I was present"}
    return entry, course, teacher, body


def open_voucher(api, number):
    """The student's unpaid voucher, with a due date that does not depend on today's date."""
    voucher = api.db.scalars(select(m.FeeVoucher).where(m.FeeVoucher.student_id == student(api, number).id)
                             .order_by(m.FeeVoucher.due_date.desc())).first()
    voucher.due_date = date.today() + timedelta(days=30)
    api.db.commit()
    return voucher


# Teacher attendance marking

def test_only_the_assigned_teacher_or_an_admin_marks_attendance(api):
    me, entry, _, teacher = a_class(api)
    for account in ("student01", "hod.cs", "finance"):
        assert mark(api, account, me, entry, "absent").status_code == 403
    assert mark(api, teacher, me, entry, "absent").json()["status"] == "absent"
    log = api.find(m.AuditLog, action="attendance_marked", entity_id=entry.id)
    assert (log.old_values, log.new_values) == ({"status": "present"}, {"status": "absent"})


def test_a_future_class_cannot_be_marked(api):
    me, entry, _, teacher = a_class(api)
    assert mark(api, teacher, me, entry, "absent", date.today() + timedelta(days=1)).status_code == 422


# Attendance correction

def test_a_correction_is_submitted_once_and_changes_nothing(api):
    entry, _, _, body = marked_absent(api)
    created = post(api, "student01", "/requests/attendance-correction", body)
    assert created.status_code == 201 and created.json()["status"] == "pending"
    api.db.refresh(entry)
    assert entry.status == "absent"
    assert post(api, "student01", "/requests/attendance-correction", body).status_code == 409


def test_a_correction_after_five_working_days_is_refused(api):
    entry, _, _, body = marked_absent(api)
    entry.updated_at = datetime.now(timezone.utc) - timedelta(days=20)
    api.db.commit()
    response = post(api, "student01", "/requests/attendance-correction", body)
    assert response.status_code == 422 and "working days" in response.json()["detail"]


def submitted(api):
    """A pending correction, with the class it is about and who may decide it."""
    entry, course, teacher, body = marked_absent(api)
    number = post(api, "student01", "/requests/attendance-correction", body).json()["id"]
    return number, entry, teacher


def paused_at(number):
    with open_checkpointer() as saver:
        config = {"configurable": {"thread_id": f"attendance-request-{number}"}}
        return approval_graph.build_graph(saver).get_state(config).next


def decide(api, account, number, decision="approved", comments=None):
    return post(api, account, f"/requests/{number}/decision", {"decision": decision, "comments": comments})


def unchanged(api, number, entry):
    api.db.refresh(entry)
    return entry.status == "absent" and api.db.get(m.Request, number).status == "pending"


def test_a_submitted_correction_is_paused_for_review(api):
    number, _, _ = submitted(api)
    assert paused_at(number) == ("human_review",)
    assert api.db.get(m.Request, number).thread_id == f"attendance-request-{number}"


@pytest.mark.parametrize("reviewer", ["teacher", "hod.cs"])
def test_approval_corrects_the_class_and_is_audited(api, reviewer):
    number, entry, teacher = submitted(api)
    account = teacher if reviewer == "teacher" else reviewer
    response = decide(api, account, number, comments="Found on the register")
    assert response.status_code == 200 and response.json()["status"] == "approved"
    api.db.refresh(entry)
    assert entry.status == "present" and paused_at(number) == ()
    change = api.find(m.AuditLog, action="attendance_corrected", entity_id=entry.id)
    assert (change.old_values, change.new_values) == ({"status": "absent"}, {"status": "present"})
    assert api.find(m.AuditLog, action="request_approved", entity_id=number)
    assert decide(api, account, number, "rejected", "Changed my mind").status_code == 409


def test_rejection_leaves_the_class_unchanged(api):
    number, entry, teacher = submitted(api)
    assert decide(api, teacher, number, "rejected").status_code == 422
    assert paused_at(number) == ("human_review",) and unchanged(api, number, entry)
    assert decide(api, teacher, number, "rejected", "Not on the register").json()["status"] == "rejected"
    api.db.refresh(entry)
    assert entry.status == "absent"


@pytest.mark.parametrize("account", ["student01", "finance", "teacher"])
def test_others_cannot_decide_a_correction(api, account):
    number, entry, teacher = submitted(api)
    if account == "teacher":  # a teacher who does not teach this course to this student
        account = next(name for name in (f"teacher{n}" for n in range(1, 6))
                       if name != teacher and api.client.get(
                           f"/requests/{number}", headers=api.login(name)).status_code == 403)
    assert decide(api, account, number).status_code == 403
    assert paused_at(number) == ("human_review",) and unchanged(api, number, entry)


def test_a_correction_without_a_pause_can_still_be_decided(api):
    number, entry, teacher = submitted(api)
    with open_checkpointer() as saver:
        saver.delete_thread(f"attendance-request-{number}")
    assert decide(api, teacher, number).status_code == 200
    api.db.refresh(entry)
    assert entry.status == "present"


def test_a_class_already_corrected_is_approved_without_another_change(api):
    number, entry, teacher = submitted(api)
    me = api.db.get(m.Student, entry.student_id)
    assert mark(api, teacher, me, entry, "present").status_code == 200
    assert decide(api, teacher, number).json()["status"] == "approved"
    assert not api.db.scalar(select(m.AuditLog).where(
        m.AuditLog.action == "attendance_corrected", m.AuditLog.entity_id == entry.id))


def test_a_failed_save_changes_nothing_and_can_be_retried(api, monkeypatch):
    number, entry, teacher = submitted(api)

    def fail(*args, **values):
        raise RuleError("Saving failed")

    with monkeypatch.context() as patch:
        patch.setattr(request_service.request_repository, "add_approval", fail)
        assert decide(api, teacher, number).status_code == 422
    api.db.rollback()
    assert unchanged(api, number, entry)
    assert decide(api, teacher, number).status_code == 200


def test_after_approval_only_the_hod_changes_the_class(api):
    number, entry, teacher = submitted(api)
    me = api.db.get(m.Student, entry.student_id)
    assert decide(api, teacher, number).status_code == 200
    refused = mark(api, teacher, me, entry, "absent")
    assert refused.status_code == 403 and "head of department" in refused.json()["detail"]
    api.db.refresh(entry)
    assert entry.status == "present"
    assert mark(api, teacher, me, entry, "present").status_code == 200  # saving it unchanged is fine
    for account in ("student01", "finance"):
        assert mark(api, account, me, entry, "absent").status_code == 403
    assert mark(api, "hod.cs", me, entry, "absent").json()["status"] == "absent"
    log = api.find(m.AuditLog, action="attendance_marked", entity_id=entry.id,
                   actor_id=api.find(m.User, email="hod.cs@university.test").id)
    assert log.new_values == {"status": "absent"}


def test_an_admin_decides_a_correction_and_may_change_the_class_after(api):
    number, entry, _ = submitted(api)
    me = api.db.get(m.Student, entry.student_id)
    assert decide(api, "admin", number).json()["status"] == "approved"
    api.db.refresh(entry)
    assert entry.status == "present"
    assert mark(api, "admin", me, entry, "absent").json()["status"] == "absent"
    admin = api.find(m.User, email="admin@university.test").id
    assert api.find(m.AuditLog, action="request_approved", entity_id=number).actor_id == admin


def test_an_admin_decides_an_exception_and_an_installment_plan(api):
    pending = api.find(m.Request, request_type="fee_installment", status="pending")
    for request in (seeded_exception(api), pending):
        response = post(api, "admin", f"/requests/{request.id}/decision", {"decision": "approved"})
        assert response.status_code == 200 and response.json()["status"] == "approved"


def test_a_rejected_correction_does_not_lock_the_class(api):
    number, entry, teacher = submitted(api)
    me = api.db.get(m.Student, entry.student_id)
    assert decide(api, teacher, number, "rejected", "Not on the register").status_code == 200
    assert mark(api, teacher, me, entry, "present").status_code == 200


# Fee installments

def test_equal_installments_add_up_to_the_amount_owed(api):
    voucher = open_voucher(api, 8)
    body = post(api, "student08", "/requests/fee-installment", {"count": 3, "reason": "Family reasons"}).json()
    parts = body["details"]["installments"]
    assert body["voucher_number"] == voucher.voucher_number and len(parts) == 3
    assert sum(Decimal(p["amount"]) for p in parts) == voucher.total_amount
    assert parts[0]["due_date"] == str(voucher.due_date)
    again = post(api, "student08", "/requests/fee-installment", {"count": 2, "reason": "Again"})
    assert again.status_code == 409


@pytest.mark.parametrize("body", [
    {"count": 4}, {"count": 1}, {},
    {"installments": [{"amount": "1.00", "due_date": "2999-01-01"}, {"amount": "2.00", "due_date": "2999-02-01"}]},
])
def test_installments_outside_the_rules_are_refused(api, body):
    open_voucher(api, 8)
    assert post(api, "student08", "/requests/fee-installment", body | {"reason": "Please"}).status_code == 422


def test_installments_cannot_be_requested_from_the_due_date(api):
    open_voucher(api, 8).due_date = date.today()
    api.db.commit()
    response = post(api, "student08", "/requests/fee-installment", {"count": 2, "reason": "Late"})
    assert response.status_code == 422 and "before the due date" in response.json()["detail"]


# Prerequisite exceptions and decisions

def seeded_exception(api):
    return api.find(m.Request, student_id=student(api, 4).id, request_type="prerequisite_exception")


@pytest.mark.parametrize("account", ["student04", "teacher1", "finance"])
def test_only_the_hod_decides_an_exception(api, account):
    path = f"/requests/{seeded_exception(api).id}/decision"
    assert post(api, account, path, {"decision": "approved"}).status_code == 403


def test_approval_opens_the_course_and_is_recorded_once(api):
    seeded = seeded_exception(api)
    path = f"/requests/{seeded.id}/decision"
    assert post(api, "hod.cs", path, {"decision": "approved", "comments": "Agreed"}).json()["status"] == "approved"
    course = api.db.get(m.Course, seeded.course_id)
    check = api.client.get(f"/students/me/prerequisites/{course.course_code}", headers=api.login("student04"))
    assert check.json()["met"] is True
    assert api.find(m.Approval, request_id=seeded.id).decision == "approved"
    assert api.find(m.AuditLog, action="request_approved", entity_id=seeded.id)
    assert post(api, "hod.cs", path, {"decision": "rejected", "comments": "No"}).status_code == 409


def test_a_rejection_needs_a_reason_and_allows_asking_again(api):
    seeded = seeded_exception(api)
    path = f"/requests/{seeded.id}/decision"
    code = api.db.get(m.Course, seeded.course_id).course_code
    body = {"course_code": code, "reason": "Please reconsider"}
    assert post(api, "student04", "/requests/prerequisite-exception", body).status_code == 409
    assert post(api, "hod.cs", path, {"decision": "rejected"}).status_code == 422
    assert post(api, "hod.cs", path, {"decision": "rejected", "comments": "Not yet"}).status_code == 200
    assert post(api, "student04", "/requests/prerequisite-exception", body).status_code == 201


def test_each_person_sees_only_their_requests(api):
    seeded = seeded_exception(api)

    def listed(account):
        return api.client.get("/requests", headers=api.login(account)).json()

    assert {r["registration_number"] for r in listed("student04")} == {student(api, 4).registration_number}
    assert {r["request_type"] for r in listed("finance")} == {"fee_installment"}
    assert seeded.id in {r["id"] for r in listed("hod.cs")}
    assert api.client.get(f"/requests/{seeded.id}", headers=api.login("student01")).status_code == 403
    assert api.client.get("/requests/999999", headers=api.login("student01")).status_code == 403


# The agent

class Chooses:
    """Plays Gemini: returns a fixed choice, then repeats the records as its answer."""

    def __init__(self, intent, **values):
        self.choice = agent.Choice(intent=intent, **values)

    def __call__(self):
        return self

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, messages):
        if self.schema is agent.Choice:
            return self.choice
        return common.Reply(opening=messages[1][1])


@pytest.fixture
def chat(api, monkeypatch):
    def send(account, message, intent="unsupported", **values):
        monkeypatch.setattr(common, "get_llm", Chooses(intent, **values))
        return post(api, account, "/agents/requests/query", {"question": message})

    return send


def ask_installments(api, chat, account="student08", number=8):
    open_voucher(api, number)
    return chat(account, "Let me pay in 2 installments", "fee_installment", installments=2).json()


def test_nothing_is_saved_until_the_student_says_yes(api, chat):
    before = pending(api, 8, "fee_installment")
    asked = ask_installments(api, chat)
    assert asked["status"] == "needs_confirmation" and "Reply yes to submit" in asked["message"]
    assert pending(api, 8, "fee_installment") == before
    done = chat("student08", "yes").json()
    assert done["requires_human_review"] and "submitted" in done["message"]
    assert pending(api, 8, "fee_installment") == before + 1
    assert "nothing waiting" in chat("student08", "yes").json()["message"]


def test_saying_no_submits_nothing(api, chat):
    ask_installments(api, chat)
    assert "Cancelled" in chat("student08", "No.").json()["message"]
    assert pending(api, 8, "fee_installment") == 0
    assert "nothing waiting" in chat("student08", "yes").json()["message"]


def test_another_students_yes_does_not_submit_mine(api, chat):
    ask_installments(api, chat)
    assert "nothing waiting" in chat("student05", "yes").json()["message"]
    assert pending(api, 8, "fee_installment") == 0


def test_records_that_change_before_yes_are_not_submitted(api, chat):
    ask_installments(api, chat)
    open_voucher(api, 8).due_date = date.today() + timedelta(days=45)
    api.db.commit()
    assert chat("student08", "yes").status_code == 409
    assert pending(api, 8, "fee_installment") == 0


def test_the_agent_asks_for_missing_details_and_explains_refusals(api, chat):
    missing = chat("student01", "My attendance is wrong", "attendance_correction").json()
    assert "course code" in missing["message"]
    refused = chat("student01", "Exception for CS101", "prerequisite_exception", course_code="CS101").json()
    assert refused["status"] == "unsupported" and "already" in refused["message"]


def test_a_correction_confirmed_by_chat_is_paused_for_review(api, chat):
    entry, course, _, _ = marked_absent(api)
    chat("student01", "Correct my attendance", "attendance_correction",
         course_code=course.course_code, class_date=entry.attendance_date)
    number = chat("student01", "yes").json()["data"]["request_id"]
    assert paused_at(number) == ("human_review",)


def test_status_lists_the_students_own_requests(api, chat):
    body = chat("student04", "What happened to my request?", "status").json()
    assert f"Request number {seeded_exception(api).id}" in body["message"]


def test_staff_are_not_offered_confirmation(chat):
    assert "Only students" in chat("finance", "approve everything", "status").json()["message"]
