"""The Academic Agent: registered courses, results, GPA, CGPA and prerequisites."""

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
from app.agents.tools import academic_tools as tools
from app.core.permissions import CurrentUser

_PROMPTS = Path(__file__).parents[1] / "prompts"
PROMPT = (_PROMPTS / "academic.md").read_text(encoding="utf-8")
ANSWER_PROMPT = (_PROMPTS / "academic_answer.md").read_text(encoding="utf-8")
AGENT = "academic"
UNSUPPORTED = ("I can show your registered courses, results, GPA and CGPA, and check the prerequisites of a "
               "course. I cannot help with that here.")
WHICH_COURSE = "Include the course code, for example CS301."


class Choice(BaseModel):
    intent: Literal["courses", "results", "gpa", "prerequisite", "unsupported"]
    course_code: str | None = Field(None, description="Only if the question names a course code")
    names_another_person: bool = False


def choose(state: AgentState) -> dict:
    choice = ask(Choice, PROMPT, state["question"])
    if not choice:
        return {"intent": "unsupported"}
    if choice.names_another_person:
        return {"intent": "needs_number"}
    return {"intent": choice.intent, "course_code": choice.course_code}


def courses(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "courses", WHICH_STUDENT, "unsupported")
    rows = [row for row in tools.results(context.db, context.user, student_id) if row[2] == "registered"]
    facts = [label(context, student_id)] + [
        f"Registered course: {course.course_code} {course.course_name}, {course.credit_hours} credit hours, "
        f"{semester}" for semester, course, _, _ in rows]
    if not rows:
        facts.append("There are no registered courses.")
    return found(facts, {"course_codes": [course.course_code for _, course, _, _ in rows]})


def _result_fact(semester, course, status, result) -> str:
    name = f"{semester}: {course.course_code} {course.course_name}, {course.credit_hours} credit hours"
    if status != "completed" or not result or result.grade is None:
        return f"{name}: {status}, no grade."
    return (f"{name}: {result.obtained_marks:.0f} of {result.total_marks:.0f} marks, grade {result.grade}, "
            f"grade points {result.grade_points}, {result.result_status}.")


def results(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "results", WHICH_STUDENT, "unsupported")
    wanted = (state.get("course_code") or "").replace("-", "").replace(" ", "").upper()
    # Courses still in progress have no result yet.
    shown = [row for row in tools.results(context.db, context.user, student_id)
             if row[2] != "registered" and (not wanted or row[1].course_code.upper() == wanted)]
    facts = [label(context, student_id), "Results are listed oldest semester first."]
    facts += [_result_fact(*row) for row in shown] or ["There are no results to show."]
    data = {"results": [{"semester": semester, "course_code": course.course_code,
                         "grade": result.grade if result else None, "status": status}
                        for semester, course, status, result in shown]}
    return found(facts, data, tools.related_policy(state["question"]))


def gpa(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "gpa", WHICH_STUDENT, "unsupported")
    summary = tools.gpa_summary(context.db, context.user, student_id)
    facts = [label(context, student_id)] + [f"GPA for {name}: {value}" for name, value in summary.semesters]
    facts.append(f"CGPA: {summary.cgpa}, over {summary.credit_hours} credit hours."
                 if summary.cgpa is not None else "There are no graded courses, so there is no GPA yet.")
    data = {"semesters": [{"semester": name, "gpa": str(value)} for name, value in summary.semesters],
            "cgpa": None if summary.cgpa is None else str(summary.cgpa), "credit_hours": summary.credit_hours}
    return found(facts, data, tools.related_policy(state["question"]))


def prerequisite(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    student_id = whose(context, state)
    if student_id is None:
        return reply_with(AGENT, "prerequisite", WHICH_STUDENT, "unsupported")
    code = state.get("course_code")
    if not code:
        return reply_with(AGENT, "prerequisite", WHICH_COURSE, "unsupported")
    check = tools.prerequisite_check(context.db, context.user, student_id, code)
    facts = [label(context, student_id), f"Course asked about: {check.course_code} {check.course_name}"]
    facts += [f"Required course: {p.course_code} {p.course_name}: {'passed' if p.passed else 'not passed'}"
              for p in check.required] or ["This course has no prerequisite."]
    if check.approved_exception:
        facts.append("A prerequisite exception has been approved for this course.")
    facts.append("The prerequisite requirement is " + ("met." if check.met else "not met."))
    if check.enrollment:
        facts.append(f"The student's enrollment in this course is already: {check.enrollment}.")
    data = {"course_code": check.course_code, "met": check.met, "approved_exception": check.approved_exception,
            "required": [{"course_code": p.course_code, "passed": p.passed} for p in check.required]}
    return found(facts, data, tools.related_policy(state["question"]))


def unsupported(state: AgentState) -> dict:
    return reply_with(AGENT, "unsupported", UNSUPPORTED, "unsupported")


@lru_cache
def build_graph():
    return build(choose, (courses, results, gpa, prerequisite), writer(AGENT, ANSWER_PROMPT),
                 (unsupported, needs_number_node(AGENT)))


def run(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return build_graph().invoke({"question": question}, context=Context(db, user))["result"]
