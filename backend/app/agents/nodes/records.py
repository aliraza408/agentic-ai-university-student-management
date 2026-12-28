"""The Student Records Agent.

Gemini only chooses which record the question asks for, and sees nothing but the question.
The records are read by tools and the reply is written here, in Python.
"""

import logging
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.contracts import AgentResult
from app.agents.state import RecordsState
from app.agents.tools import records_tools as tools
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable
from app.core.llm import get_llm
from app.core.permissions import CurrentUser

logger = logging.getLogger(__name__)

PROMPT = (Path(__file__).parents[1] / "prompts" / "records.md").read_text(encoding="utf-8")
AGENT = "student_records"
UNSUPPORTED = ("I can show your profile, registered courses, attendance, fees, payments and whether your attendance "
               "allows you to sit the exams. I cannot help with that here.")
WHICH_STUDENT = "Include the student's registration number, for example FA25-CS-001."


class Choice(BaseModel):
    intent: Literal["profile", "courses", "attendance", "fees", "payments", "exam_eligibility",
                    "unsupported"]
    course_code: str | None = Field(None, description="Only if the question names a course code")
    names_another_person: bool = False


@dataclass(frozen=True)
class Context:
    """Set by the backend from the login. Nothing in the question or the model can change it."""

    db: Session
    user: CurrentUser


def _result(intent: str, message: str, status: str = "ok", **values) -> dict:
    return {"result": AgentResult(status=status, agent=AGENT, intent=intent, message=message, **values)}


def choose(state: RecordsState) -> dict:
    model = get_llm().with_structured_output(Choice)
    try:
        choice = model.invoke([("system", PROMPT), ("human", state["question"])])
    except Exception as error:  # the client raises many unrelated types
        logger.warning("Gemini request failed: %s", type(error).__name__)
        raise ServiceUnavailable("The language model is not available right now") from error
    if not choice:
        return {"intent": "unsupported"}
    if choice.names_another_person:
        return {"intent": "needs_number"}
    return {"intent": choice.intent, "course_code": choice.course_code}


def _heading(context: Context, student_id: int) -> tuple[str, str]:
    """Says whose records follow, so a reply about someone else is never mistaken."""
    student, name = tools.profile(context.db, context.user, student_id)
    return name, student.registration_number


def _whose(context: Context, state: RecordsState) -> int | None:
    return tools.target_student(context.db, context.user, state["question"])


def profile(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("profile", WHICH_STUDENT, "unsupported")
    student, name = tools.profile(context.db, context.user, student_id)
    message = (f"{name} ({student.registration_number}): admitted {student.admission_year}, "
               f"currently in semester {student.current_semester}.")
    return _result("profile", message, data={
        "full_name": name, "registration_number": student.registration_number,
        "admission_year": student.admission_year, "current_semester": student.current_semester})


def courses(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("courses", WHICH_STUDENT, "unsupported")
    name, number = _heading(context, student_id)
    rows = tools.registered_courses(context.db, context.user, student_id)
    lines = [f"{course.course_code} {course.course_name} ({course.credit_hours} credit hours), {semester}"
             for semester, course, _, _ in rows]
    message = (f"Registered courses of {name} ({number}):\n" + "\n".join(lines)
               if lines else f"{name} ({number}) has no registered courses.")
    return _result("courses", message, data={"course_codes": [row[1].course_code for row in rows]})


def _attendance_line(row) -> str:
    figures = row.figures
    if figures.percentage is None:
        return f"{row.course_code} {row.course_name}: no classes recorded yet."
    excused = f", {figures.excused} excused" if figures.excused else ""
    verdict = "meets" if figures.meets_minimum else "below"
    line = (f"{row.course_code} {row.course_name}: {figures.percentage}% "
            f"({figures.attended} of {figures.held} classes{excused}), {verdict} the "
            f"{get_settings().attendance_minimum_percent}% minimum.")
    if row.correction_pending:
        line += " A correction request is pending, so this is under review."
    return line


def _attendance_data(rows) -> dict:
    return {"courses": [{
        "course_code": row.course_code, "attended": row.figures.attended, "held": row.figures.held,
        "excused": row.figures.excused, "percentage": None if row.figures.percentage is None
        else str(row.figures.percentage), "meets_minimum": row.figures.meets_minimum,
        "correction_pending": row.correction_pending} for row in rows]}


def _attendance(state: RecordsState, context: Context, intent: str):
    """(whose, rows), or (None, reply) when there is nothing to show."""
    student_id = _whose(context, state)
    if student_id is None:
        return None, _result(intent, WHICH_STUDENT, "unsupported")
    # Attendance is checked first: a teacher may see it without seeing the rest of the profile.
    rows = tools.attendance(context.db, context.user, student_id, state.get("course_code"))
    # A student who got this far can only be reading their own records.
    who = ("Your" if context.user.role == "student"
           else f"{tools.registration_number(context.db, student_id)}")
    if not rows:
        return None, _result(intent, f"{_possessive(who)} registered courses have no matching attendance to show.")
    return who, rows


def _possessive(who: str) -> str:
    return who if who == "Your" else f"{who}'s"


def attendance(state: RecordsState, runtime: Runtime[Context]) -> dict:
    who, rows = _attendance(state, runtime.context, "attendance")
    if who is None:
        return rows
    message = f"{_possessive(who)} attendance:\n" + "\n".join(_attendance_line(row) for row in rows)
    return _result("attendance", message, data=_attendance_data(rows))


def exam_eligibility(state: RecordsState, runtime: Runtime[Context]) -> dict:
    who, rows = _attendance(state, runtime.context, "exam_eligibility")
    if who is None:
        return rows
    sources = tools.eligibility_policy()
    message = f"{_possessive(who)} attendance for examination eligibility:\n" + "\n".join(_attendance_line(r) for r in rows)
    message += ("\nThis checks attendance only. Coursework, holds and approved exceptions are not checked, "
                "so confirm your status with the Examinations Office.")
    if sources:
        message += "\nSources: " + "; ".join(f"{s.title}, {s.section} (page {s.page})" for s in sources)
    else:
        message += "\nThe policy text could not be checked just now."
    return _result("exam_eligibility", message, "ok" if sources else "partial",
                   data=_attendance_data(rows), sources=sources)


def fees(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("fees", WHICH_STUDENT, "unsupported")
    rows = tools.fees(context.db, context.user, student_id)
    owing = [(voucher, voucher.total_amount - paid) for voucher, paid in rows if voucher.total_amount > paid]
    total = sum((amount for _, amount in owing), start=0)
    lines = [f"{voucher.voucher_number}: PKR {amount:,.2f} outstanding, due {voucher.due_date:%d %B %Y}"
             + (" (overdue)" if voucher.due_date < date.today() else "")
             for voucher, amount in owing]
    message = (f"Outstanding balance: PKR {total:,.2f}.\n" + "\n".join(lines)
               if owing else "There is no outstanding fee balance.")
    return _result("fees", message, data={"outstanding": f"{total:.2f}", "vouchers": [
        {"voucher_number": v.voucher_number, "outstanding": f"{amount:.2f}", "due_date": v.due_date.isoformat()}
        for v, amount in owing]})


def payments(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("payments", WHICH_STUDENT, "unsupported")
    rows = tools.payments(context.db, context.user, student_id)
    total = sum((payment.amount for payment, _ in rows), start=0)
    lines = [f"{payment.payment_date:%d %B %Y}: PKR {payment.amount:,.2f} for {voucher} by "
             f"{payment.payment_method.replace('_', ' ')}, reference {payment.reference_number}"
             for payment, voucher in rows]
    message = (f"Payments recorded, PKR {total:,.2f} in total:\n" + "\n".join(lines)
               if rows else "No payments are recorded.")
    return _result("payments", message, data={"total_paid": f"{total:.2f}", "payments": [
        {"reference_number": p.reference_number, "voucher_number": voucher, "amount": f"{p.amount:.2f}",
         "payment_date": p.payment_date.isoformat()} for p, voucher in rows]})


def unsupported(state: RecordsState) -> dict:
    return _result("unsupported", UNSUPPORTED, "unsupported")


def needs_number(state: RecordsState) -> dict:
    return _result("unsupported", WHICH_STUDENT, "unsupported")


@lru_cache
def build_graph():
    graph = StateGraph(RecordsState, context_schema=Context)
    graph.add_node("choose", choose)
    graph.add_edge(START, "choose")
    handlers = (profile, courses, attendance, fees, payments, exam_eligibility, unsupported, needs_number)
    for handler in handlers:
        graph.add_node(handler.__name__, handler)
        graph.add_edge(handler.__name__, END)
    graph.add_conditional_edges("choose", lambda state: state["intent"], [h.__name__ for h in handlers])
    return graph.compile()


def run(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return build_graph().invoke({"question": question}, context=Context(db, user))["result"]
