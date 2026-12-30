"""The Request Management Agent: prepares a request, pauses for the student's "yes", then submits it.

choose:  Gemini picks the request type and details, seeing only the message and today's date.
prepare: every rule is checked; nothing is written.
confirm: the graph pauses. Python, not the model, reads the yes or no.
submit:  the rules are checked again and the request is saved as pending for staff.
"""

from datetime import date
from pathlib import Path
from typing import Literal

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.checkpointer import open_checkpointer
from app.agents.common import Context, ask, found, reply_with, writer
from app.agents.contracts import AgentResult
from app.agents.state import AgentState
from app.agents.tools import request_tools as tools
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, RuleError
from app.core.permissions import CurrentUser

_PROMPTS = Path(__file__).parents[1] / "prompts"
PROMPT = (_PROMPTS / "request.md").read_text(encoding="utf-8")
ANSWER_PROMPT = (_PROMPTS / "request_answer.md").read_text(encoding="utf-8")
AGENT = "request_management"

YES = {"yes", "y", "yes please", "confirm", "submit"}
NO = {"no", "n", "cancel"}
STUDENTS_ONLY = "Only students submit requests here. Staff review them under /requests."
NOTHING_WAITING = "There is nothing waiting for your confirmation. Send your request first."
UNSUPPORTED = ("I can submit an attendance correction, a fee installment request or a prerequisite exception, "
               "and tell you the status of your requests. I cannot help with that here.")
REVIEWERS = {"attendance_correction": "your teacher or head of department",
             "fee_installment": "the Finance Officer",
             "prerequisite_exception": "the head of department"}


class Choice(BaseModel):
    intent: Literal["attendance_correction", "fee_installment", "prerequisite_exception", "status",
                    "unsupported"]
    course_code: str | None = None
    class_date: date | None = None
    requested_status: Literal["present", "excused"] = "present"
    installments: int | None = None
    voucher_number: str | None = Field(None, description="Only if the message names a voucher")


QUESTIONS = {"attendance_correction": "Which course code and which class date should I correct?",
             "fee_installment": "How many installments would you like?",
             "prerequisite_exception": "Which course code is the exception for?"}


def is_answer(message: str) -> bool:
    """True for a plain yes or no, which answers a request waiting for confirmation."""
    return message.strip().lower().rstrip(".!") in YES | NO


def _thread(user: CurrentUser, conversation: str | None) -> str:
    """One paused request per user and chat. The thread comes from the login, never from the message."""
    return f"request-confirmation-{user.id}" + (f"-{conversation}" if conversation else "")


def discard(user: CurrentUser, conversation: str | None = None) -> None:
    with open_checkpointer() as saver:
        saver.delete_thread(_thread(user, conversation))


def _missing(choice: Choice) -> str | None:
    """What the student still has to say."""
    if choice.intent == "attendance_correction" and not (choice.course_code and choice.class_date):
        return "Please send your request again with the course code and the date of the class."
    if choice.intent == "fee_installment" and not choice.installments:
        return (f"Please send your request again with the number of installments, "
                f"2 to {get_settings().max_installments}.")
    if choice.intent == "prerequisite_exception" and not choice.course_code:
        return "Please send your request again with the course code."
    return None


def choose(state: AgentState) -> dict:
    choice = ask(Choice, f"{PROMPT}\nToday is {date.today():%A %d %B %Y}.", state["question"])
    if not choice or choice.intent == "unsupported":
        return {"intent": "unsupported"}
    if choice.intent == "status":
        return {"intent": "status"}
    if missing := _missing(choice):
        if state.get("remembers"):  # in a chat, the next message can give just the missing detail
            missing = QUESTIONS[choice.intent]
        return reply_with(AGENT, choice.intent, missing, "unsupported") | {"intent": choice.intent}
    details = {
        "attendance_correction": lambda: {"course_code": choice.course_code, "day": choice.class_date.isoformat(),
                                          "requested_status": choice.requested_status},
        "fee_installment": lambda: {"count": choice.installments, "voucher_number": choice.voucher_number},
        "prerequisite_exception": lambda: {"course_code": choice.course_code},
    }[choice.intent]()
    return {"intent": "prepare", "request_type": choice.intent, "details": details}


def prepare(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    try:
        draft = tools.prepare(context.db, context.user, state["request_type"], state["details"])
    except (RuleError, NotFoundError, ConflictError) as error:
        return reply_with(AGENT, state["request_type"], error.message, "unsupported")
    return {"summary": draft.summary}


def confirm(state: AgentState) -> dict:
    # LangGraph runs this node again on resume, so it only pauses.
    return {"confirmed": interrupt(state["summary"])}


def submit(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    kind = state["request_type"]
    if not state["confirmed"]:
        return reply_with(AGENT, kind, "Cancelled. Nothing was submitted.")
    request = tools.submit(context.db, context.user, kind, state["details"], state["question"], state["summary"])
    message = (f"Your request number {request.id} has been submitted. It is pending review by "
               f"{REVIEWERS[kind]}. Nothing in your records has changed yet.")
    return reply_with(AGENT, kind, message, data={"request_id": request.id, "status": request.status},
                      requires_human_review=True)


def status(state: AgentState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    requests = tools.my_requests(context.db, context.user)
    facts = ["These are the requests of the student who is asking."]
    for row in requests:
        about = " ".join(str(part) for part in (row.course_code, row.voucher_number, row.attendance_date) if part)
        comment = f" Reviewer's comment: {row.decision_comments}" if row.decision_comments else ""
        facts.append(f"Request number {row.id}: {row.request_type.replace('_', ' ')} for {about}, "
                     f"{row.status}.{comment}")
    if not requests:
        facts.append("No requests have been submitted.")
    return found(facts, {"requests": [{"request_id": r.id, "status": r.status} for r in requests]})


def unsupported(state: AgentState) -> dict:
    return reply_with(AGENT, "unsupported", UNSUPPORTED, "unsupported")


def build_graph(checkpointer):
    graph = StateGraph(AgentState, context_schema=Context)
    for node in (choose, prepare, confirm, submit, status, unsupported):
        graph.add_node(node.__name__, node)
    graph.add_node("write", writer(AGENT, ANSWER_PROMPT))
    graph.add_edge(START, "choose")
    graph.add_conditional_edges("choose", lambda state: END if "result" in state else state["intent"],
                                [END, "prepare", "status", "unsupported"])
    graph.add_conditional_edges("prepare", lambda state: END if "result" in state else "confirm", [END, "confirm"])
    graph.add_edge("confirm", "submit")
    graph.add_edge("status", "write")
    for name in ("submit", "write", "unsupported"):
        graph.add_edge(name, END)
    return graph.compile(checkpointer=checkpointer)


def _plain(intent: str, message: str, status: str = "unsupported") -> AgentResult:
    return reply_with(AGENT, intent, message, status)["result"]


def run(db: Session, user: CurrentUser, question: str, conversation: str | None = None) -> AgentResult:
    if user.role != "student":
        return _plain("unsupported", STUDENTS_ONLY)
    thread = _thread(user, conversation)
    config = {"configurable": {"thread_id": thread}}
    context = Context(db, user)
    word = question.strip().lower().rstrip(".!")
    with open_checkpointer() as saver:
        graph = build_graph(saver)
        if word in YES | NO:
            if not graph.get_state(config).next:
                return _plain("confirmation", NOTHING_WAITING)
            try:
                return graph.invoke(Command(resume=word in YES), config, context=context)["result"]
            finally:
                saver.delete_thread(thread)
        saver.delete_thread(thread)  # a new message replaces a request that was not confirmed
        state = graph.invoke({"question": question, "remembers": bool(conversation)}, config, context=context)
        if "__interrupt__" not in state:
            saver.delete_thread(thread)
            return state["result"]
        return _plain(state["request_type"],
                      f"You want to {state['summary']}. Reply yes to submit, or no to cancel.",
                      "needs_confirmation")
