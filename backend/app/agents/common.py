"""What the specialist agents share.

Each is a graph of the same shape:
choose: Gemini picks the intent, seeing only the question.
lookup: tools read the records, check permission and calculate the figures.
write:  Gemini words the reply from those figures and the related policy passages.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.contracts import AgentResult, Source
from app.agents.state import AgentState
from app.agents.tools.common_tools import registration_number, target_student
from app.core.exceptions import ServiceUnavailable
from app.core.llm import get_llm
from app.core.permissions import CurrentUser

logger = logging.getLogger(__name__)

WHICH_STUDENT = "Include the student's registration number, for example FA25-CS-001."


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


def ask(schema: type[BaseModel], instructions: str, text: str):
    model = get_llm().with_structured_output(schema)
    try:
        return model.invoke([("system", instructions), ("human", text)])
    except Exception as error:  # the client raises many unrelated types
        logger.warning("Gemini request failed: %s", type(error).__name__)
        raise ServiceUnavailable("The language model is not available right now") from error


def reply_with(agent: str, intent: str, message: str, status: str = "ok", **values) -> dict:
    return {"result": AgentResult(status=status, agent=agent, intent=intent, message=message, **values)}


def whose(context: Context, state: AgentState) -> int | None:
    return target_student(context.db, context.user, state["question"])


def label(context: Context, student_id: int) -> str:
    """Tells the writer whose records these are, without sending more identity than needed."""
    if context.user.role == "student":
        return "These are the records of the student who is asking."
    number = registration_number(context.db, student_id)
    return f"These are the records of student {number}. The person asking is a staff member."


def found(facts: list[str], data: dict, passages=()) -> dict:
    return {"facts": facts, "data": data, "passages": list(passages)}


def writer(agent: str, instructions: str, always_cite: tuple[str, ...] = ()) -> Callable:
    """The last node: Gemini words the reply. Intents in `always_cite` cite every passage given."""

    def write(state: AgentState) -> dict:
        passages = state["passages"]
        numbered = "\n\n".join(f"[{number}] {chunk.title}, {chunk.section}\n{chunk.text}"
                               for number, chunk in enumerate(passages, start=1))
        text = (f"Question: {state['question']}\n\nRecords:\n" + "\n".join(state["facts"])
                + f"\n\nPolicy passages:\n{numbered or 'None'}")
        reply = ask(Reply, instructions, text)
        if not reply or not reply.opening.strip():
            raise ServiceUnavailable("The language model did not return an answer")
        cite_all = state["intent"] in always_cite
        used = passages if cite_all else [passages[n - 1] for n in dict.fromkeys(reply.passages_used)
                                          if 0 < n <= len(passages)]
        sources = [Source(title=c.title, document_code=c.document_code, section=c.section, page=c.page)
                   for c in used]
        lines = [f"- {line.strip().removeprefix('- ')}" for line in reply.details if line.strip()]
        message = "\n".join(part for part in (reply.opening.strip(), *lines, reply.next_step.strip()) if part)
        if sources:
            message += "\n\nSources: " + "; ".join(f"{s.title}, {s.section} (page {s.page})" for s in sources)
        status = "partial" if cite_all and not passages else "ok"
        return reply_with(agent, state["intent"], message, status, data=state["data"], sources=sources)

    return write


def build(choose: Callable, lookups: tuple, write: Callable, fixed: tuple):
    """`fixed` nodes reply at once: there is nothing to look up, so nothing for Gemini to write."""
    graph = StateGraph(AgentState, context_schema=Context)
    graph.add_node("choose", choose)
    graph.add_node("write", write)
    graph.add_edge(START, "choose")
    for node in (*lookups, *fixed):
        graph.add_node(node.__name__, node)
    for node in lookups:
        graph.add_conditional_edges(node.__name__, lambda state: END if "result" in state else "write",
                                    [END, "write"])
    for name in ("write", *(node.__name__ for node in fixed)):
        graph.add_edge(name, END)
    graph.add_conditional_edges("choose", lambda state: state["intent"],
                                [node.__name__ for node in (*lookups, *fixed)])
    return graph.compile()


def needs_number_node(agent: str) -> Callable:
    def needs_number(state: AgentState, runtime: Runtime[Context]) -> dict:
        return reply_with(agent, "unsupported", WHICH_STUDENT, "unsupported")

    return needs_number
