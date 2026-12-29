"""The Student Records Agent.

choose: Gemini picks which record the question asks for, seeing only the question.
lookup: tools read the records, check permission and calculate the figures.
write:  Gemini words the reply from those figures and the related policy passages.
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

from app.agents.contracts import AgentResult, Source
from app.agents.state import RecordsState
from app.agents.tools import records_tools as tools
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable
from app.core.llm import get_llm
from app.core.permissions import CurrentUser

logger = logging.getLogger(__name__)

_PROMPTS = Path(__file__).parents[1] / "prompts"
PROMPT = (_PROMPTS / "records.md").read_text(encoding="utf-8")
ANSWER_PROMPT = (_PROMPTS / "records_answer.md").read_text(encoding="utf-8")
AGENT = "student_records"
UNSUPPORTED = ("I can show your profile, registered courses, attendance, fees, payments and whether your attendance "
               "allows you to sit the exams. I cannot help with that here.")
WHICH_STUDENT = "Include the student's registration number, for example FA25-CS-001."


class Choice(BaseModel):
    intent: Literal["profile", "courses", "attendance", "fees", "payments", "exam_eligibility",
                    "unsupported"]
    course_code: str | None = Field(None, description="Only if the question names a course code")
    names_another_person: bool = False


class Reply(BaseModel):
    opening: str = Field(description="The direct answer to the question")
    details: list[str] = Field(default_factory=list, description="One subject or item each")
    next_step: str = Field("", description="What to do next, or an empty string")
    passages_used: list[int] = Field(default_factory=list, description="Numbers of the policy passages used")


@dataclass(frozen=True)
class Context:
    """Set by the backend from the login. Nothing in the question or the model can change it."""

    db: Session
    user: CurrentUser


def _result(intent: str, message: str, status: str = "ok", **values) -> dict:
    return {"result": AgentResult(status=status, agent=AGENT, intent=intent, message=message, **values)}


def _ask(schema: type[BaseModel], instructions: str, text: str):
    model = get_llm().with_structured_output(schema)
    try:
        return model.invoke([("system", instructions), ("human", text)])
    except Exception as error:  # the client raises many unrelated types
        logger.warning("Gemini request failed: %s", type(error).__name__)
        raise ServiceUnavailable("The language model is not available right now") from error


def choose(state: RecordsState) -> dict:
    choice = _ask(Choice, PROMPT, state["question"])
    if not choice:
        return {"intent": "unsupported"}
    if choice.names_another_person:
        return {"intent": "needs_number"}
    return {"intent": choice.intent, "course_code": choice.course_code}


def _whose(context: Context, state: RecordsState) -> int | None:
    return tools.target_student(context.db, context.user, state["question"])


def _label(context: Context, student_id: int) -> str:
    """Tells the writer whose records these are, without sending more identity than needed."""
    if context.user.role == "student":
        return "These are the records of the student who is asking."
    number = tools.registration_number(context.db, student_id)
    return f"These are the records of student {number}. The person asking is a staff member."


def _found(facts: list[str], data: dict, passages=()) -> dict:
    return {"facts": facts, "data": data, "passages": list(passages)}


def profile(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("profile", WHICH_STUDENT, "unsupported")
    student, name = tools.profile(context.db, context.user, student_id)
    data = {"full_name": name, "registration_number": student.registration_number,
            "admission_year": student.admission_year, "current_semester": student.current_semester}
    facts = [_label(context, student_id), f"Name: {name}",
             f"Registration number: {student.registration_number}",
             f"Admission year: {student.admission_year}", f"Current semester: {student.current_semester}"]
    return _found(facts, data)


def courses(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("courses", WHICH_STUDENT, "unsupported")
    rows = tools.registered_courses(context.db, context.user, student_id)
    facts = [_label(context, student_id)] + [
        f"Registered course: {course.course_code} {course.course_name}, {course.credit_hours} credit hours, "
        f"{semester}" for semester, course, _, _ in rows]
    if not rows:
        facts.append("There are no registered courses.")
    return _found(facts, {"course_codes": [row[1].course_code for row in rows]})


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


def _attendance(state: RecordsState, context: Context, intent: str) -> dict:
    student_id = _whose(context, state)
    if student_id is None:
        return _result(intent, WHICH_STUDENT, "unsupported")
    # Attendance is checked first: a teacher may see it without seeing the rest of the profile.
    rows = tools.attendance(context.db, context.user, student_id, state.get("course_code"))
    facts = [_label(context, student_id)] + [_attendance_fact(row) for row in rows]
    if not rows:
        facts.append("No registered course matches, so there is no attendance to show.")
    data = {"courses": [{
        "course_code": row.course_code, "attended": row.figures.attended, "held": row.figures.held,
        "excused": row.figures.excused, "percentage": None if row.figures.percentage is None
        else str(row.figures.percentage), "meets_minimum": row.figures.meets_minimum,
        "correction_pending": row.correction_pending} for row in rows]}
    return _found(facts, data)


def attendance(state: RecordsState, runtime: Runtime[Context]) -> dict:
    found = _attendance(state, runtime.context, "attendance")
    if "facts" in found:
        found["passages"] = tools.related_policy(state["question"])
    return found


def exam_eligibility(state: RecordsState, runtime: Runtime[Context]) -> dict:
    found = _attendance(state, runtime.context, "exam_eligibility")
    if "facts" in found:
        found["passages"] = tools.eligibility_policy()
        found["facts"].append(
            "Only attendance was checked. Coursework, holds and approved exceptions were not, "
            "so eligibility must be confirmed with the Examinations Office.")
        if not found["passages"]:
            found["facts"].append("The policy text could not be checked just now.")
    return found


def fees(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("fees", WHICH_STUDENT, "unsupported")
    rows = tools.fees(context.db, context.user, student_id)
    owing = [(voucher, voucher.total_amount - paid) for voucher, paid in rows if voucher.total_amount > paid]
    total = sum((amount for _, amount in owing), start=0)
    facts = [_label(context, student_id), f"Total outstanding fee balance: PKR {total:,.2f}"] + [
        f"Voucher {voucher.voucher_number}: PKR {amount:,.2f} outstanding, due {voucher.due_date:%d %B %Y}"
        + (" (overdue)" if voucher.due_date < date.today() else "") for voucher, amount in owing]
    data = {"outstanding": f"{total:.2f}", "vouchers": [
        {"voucher_number": v.voucher_number, "outstanding": f"{amount:.2f}", "due_date": v.due_date.isoformat()}
        for v, amount in owing]}
    return _found(facts, data, tools.related_policy(state["question"]))


def payments(state: RecordsState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = _whose(context, state)
    if student_id is None:
        return _result("payments", WHICH_STUDENT, "unsupported")
    rows = tools.payments(context.db, context.user, student_id)
    total = sum((payment.amount for payment, _ in rows), start=0)
    facts = [_label(context, student_id), f"Total of recorded payments: PKR {total:,.2f}"] + [
        f"Payment on {payment.payment_date:%d %B %Y}: PKR {payment.amount:,.2f} for voucher {voucher} by "
        f"{payment.payment_method.replace('_', ' ')}, reference {payment.reference_number}"
        for payment, voucher in rows]
    if not rows:
        facts.append("No payments are recorded.")
    data = {"total_paid": f"{total:.2f}", "payments": [
        {"reference_number": p.reference_number, "voucher_number": voucher, "amount": f"{p.amount:.2f}",
         "payment_date": p.payment_date.isoformat()} for p, voucher in rows]}
    return _found(facts, data)


def write(state: RecordsState) -> dict:
    passages = state["passages"]
    numbered = "\n\n".join(f"[{number}] {chunk.title}, {chunk.section}\n{chunk.text}"
                           for number, chunk in enumerate(passages, start=1))
    text = (f"Question: {state['question']}\n\nRecords:\n" + "\n".join(state["facts"])
            + f"\n\nPolicy passages:\n{numbered or 'None'}")
    reply = _ask(Reply, ANSWER_PROMPT, text)
    if not reply or not reply.opening.strip():
        raise ServiceUnavailable("The language model did not return an answer")
    # The eligibility rule is always cited; elsewhere only what the answer relied on.
    used = (passages if state["intent"] == "exam_eligibility"
            else [passages[n - 1] for n in dict.fromkeys(reply.passages_used) if 0 < n <= len(passages)])
    sources = [Source(title=c.title, document_code=c.document_code, section=c.section, page=c.page) for c in used]
    lines = [f"- {line.strip().removeprefix('- ')}" for line in reply.details if line.strip()]
    message = "\n".join(part for part in (reply.opening.strip(), *lines, reply.next_step.strip()) if part)
    if sources:
        message += "\n\nSources: " + "; ".join(f"{s.title}, {s.section} (page {s.page})" for s in sources)
    status = "partial" if state["intent"] == "exam_eligibility" and not passages else "ok"
    return _result(state["intent"], message, status, data=state["data"], sources=sources)


def unsupported(state: RecordsState) -> dict:
    return _result("unsupported", UNSUPPORTED, "unsupported")


def needs_number(state: RecordsState) -> dict:
    return _result("unsupported", WHICH_STUDENT, "unsupported")


@lru_cache
def build_graph():
    graph = StateGraph(RecordsState, context_schema=Context)
    graph.add_node("choose", choose)
    graph.add_edge(START, "choose")
    lookups = (profile, courses, attendance, fees, payments, exam_eligibility)
    fixed = (unsupported, needs_number)  # nothing to look up, so nothing for Gemini to write
    for node in (*lookups, write, *fixed):
        graph.add_node(node.__name__, node)
    for node in lookups:
        graph.add_conditional_edges(node.__name__, lambda state: END if "result" in state else "write",
                                    [END, "write"])
    for node in (write, *fixed):
        graph.add_edge(node.__name__, END)
    graph.add_conditional_edges("choose", lambda state: state["intent"],
                                [node.__name__ for node in (*lookups, *fixed)])
    return graph.compile()


def run(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return build_graph().invoke({"question": question}, context=Context(db, user))["result"]
