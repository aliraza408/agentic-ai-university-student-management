"""The Student Records Agent: profile, courses, attendance, fees, payments and exam eligibility."""

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from langgraph.runtime import Runtime
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.common import (WHICH_STUDENT, Context, ask, build, found, label, needs_number_node,
                               reply_with, whose, writer)
from app.agents.contracts import AgentResult
from app.agents.state import AgentState
from app.agents.tools import records_tools as tools
from app.core.config import get_settings
from app.core.permissions import CurrentUser

_PROMPTS = Path(__file__).parents[1] / "prompts"
PROMPT = (_PROMPTS / "records.md").read_text(encoding="utf-8")
ANSWER_PROMPT = (_PROMPTS / "records_answer.md").read_text(encoding="utf-8")
AGENT = "student_records"
UNSUPPORTED = ("I can show your profile, registered courses, attendance, fees, payments and whether your attendance "
               "allows you to sit the exams. I cannot help with that here.")


class Choice(BaseModel):
    intent: Literal["profile", "courses", "attendance", "fees", "payments", "exam_eligibility",
                    "unsupported"]
    course_code: str | None = Field(None, description="Only if the question names a course code")
    names_another_person: bool = False


def choose(state: AgentState) -> dict:
    choice = ask(Choice, PROMPT, state["question"])
    if not choice:
        return {"intent": "unsupported"}
    if choice.names_another_person:
        return {"intent": "needs_number"}
    return {"intent": choice.intent, "course_code": choice.course_code}


def profile(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "profile", WHICH_STUDENT, "unsupported")
    student, name = tools.profile(context.db, context.user, student_id)
    data = {"full_name": name, "registration_number": student.registration_number,
            "admission_year": student.admission_year, "current_semester": student.current_semester}
    facts = [label(context, student_id), f"Name: {name}",
             f"Registration number: {student.registration_number}",
             f"Admission year: {student.admission_year}", f"Current semester: {student.current_semester}"]
    return found(facts, data)


def courses(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "courses", WHICH_STUDENT, "unsupported")
    rows = tools.registered_courses(context.db, context.user, student_id)
    facts = [label(context, student_id)] + [
        f"Registered course: {course.course_code} {course.course_name}, {course.credit_hours} credit hours, "
        f"{semester}" for semester, course, _, _ in rows]
    if not rows:
        facts.append("There are no registered courses.")
    return found(facts, {"course_codes": [row[1].course_code for row in rows]})


def _attendance_fact(row) -> str:
    figures = row.figures
    name = f"{row.course_code} {row.course_name}"
    if figures.percentage is None:
        return f"{name}: no classes recorded yet."
    minimum = get_settings().attendance_minimum_percent
    verdict = "meets" if figures.meets_minimum else "is below"
    fact = (f"{name}: {figures.percentage}% attendance; attended {figures.attended}, absent {figures.absent}, "
            f"excused {figures.excused}, classes held {figures.held}; {verdict} the {minimum}% minimum.")
    if row.correction_pending:
        fact += " A correction request is pending, so this figure is under review."
    return fact


def _attendance(state: AgentState, context: Context, intent: str) -> dict:
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, intent, WHICH_STUDENT, "unsupported")
    # Attendance is checked first: a teacher may see it without seeing the rest of the profile.
    rows = tools.attendance(context.db, context.user, student_id, state.get("course_code"))
    facts = [label(context, student_id)] + [_attendance_fact(row) for row in rows]
    if not rows:
        facts.append("No registered course matches, so there is no attendance to show.")
    data = {"courses": [{
        "course_code": row.course_code, "attended": row.figures.attended, "held": row.figures.held,
        "excused": row.figures.excused, "percentage": None if row.figures.percentage is None
        else str(row.figures.percentage), "meets_minimum": row.figures.meets_minimum,
        "correction_pending": row.correction_pending} for row in rows]}
    return found(facts, data)


def attendance(state: AgentState, runtime: Runtime[Context]) -> dict:
    found = _attendance(state, runtime.context, "attendance")
    if "facts" in found:
        found["passages"] = tools.related_policy(state["question"])
    return found


def exam_eligibility(state: AgentState, runtime: Runtime[Context]) -> dict:
    found = _attendance(state, runtime.context, "exam_eligibility")
    if "facts" in found:
        found["passages"] = tools.eligibility_policy()
        found["facts"].append(
            "Only attendance was checked. Coursework, holds and approved exceptions were not, "
            "so eligibility must be confirmed with the Examinations Office.")
        if not found["passages"]:
            found["facts"].append("The policy text could not be checked just now.")
    return found


def fees(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "fees", WHICH_STUDENT, "unsupported")
    rows = tools.fees(context.db, context.user, student_id)
    owing = [(voucher, voucher.total_amount - paid) for voucher, paid in rows if voucher.total_amount > paid]
    total = sum((amount for _, amount in owing), start=0)
    facts = [label(context, student_id), f"Total outstanding fee balance: PKR {total:,.2f}"] + [
        f"Voucher {voucher.voucher_number}: PKR {amount:,.2f} outstanding, due {voucher.due_date:%d %B %Y}"
        + (" (overdue)" if voucher.due_date < date.today() else "") for voucher, amount in owing]
    data = {"outstanding": f"{total:.2f}", "vouchers": [
        {"voucher_number": v.voucher_number, "outstanding": f"{amount:.2f}", "due_date": v.due_date.isoformat()}
        for v, amount in owing]}
    return found(facts, data, tools.related_policy(state["question"]))


def payments(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "payments", WHICH_STUDENT, "unsupported")
    rows = tools.payments(context.db, context.user, student_id)
    total = sum((payment.amount for payment, _ in rows), start=0)
    facts = [label(context, student_id), f"Total of recorded payments: PKR {total:,.2f}"] + [
        f"Payment on {payment.payment_date:%d %B %Y}: PKR {payment.amount:,.2f} for voucher {voucher} by "
        f"{payment.payment_method.replace('_', ' ')}, reference {payment.reference_number}"
        for payment, voucher in rows]
    if not rows:
        facts.append("No payments are recorded.")
    data = {"total_paid": f"{total:.2f}", "payments": [
        {"reference_number": p.reference_number, "voucher_number": voucher, "amount": f"{p.amount:.2f}",
         "payment_date": p.payment_date.isoformat()} for p, voucher in rows]}
    return found(facts, data)


def unsupported(state: AgentState) -> dict:
    return reply_with(AGENT, "unsupported", UNSUPPORTED, "unsupported")


@lru_cache
def build_graph():
    return build(choose, (profile, courses, attendance, fees, payments, exam_eligibility),
                 writer(AGENT, ANSWER_PROMPT, always_cite=("exam_eligibility",)),
                 (unsupported, needs_number_node(AGENT)))


def run(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return build_graph().invoke({"question": question}, context=Context(db, user))["result"]
