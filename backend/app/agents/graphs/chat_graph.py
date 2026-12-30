"""The chat graph: the Supervisor hands a message to one or more agents and gathers their results.

supervisor:  plans the steps on the first visit, then sends each in turn; it regains control after each.
agents:      academic, student_records, request_management, knowledge.
final:       one reply, added with the message to the conversation the checkpointer keeps.
"""

from contextvars import Context as EmptyContext
from dataclasses import dataclass
from operator import add
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.agents.common import Context
from app.agents.contracts import AgentResult
from app.agents.nodes import academic, knowledge, records, request, supervisor
from app.core.exceptions import AppError, PermissionDenied, ServiceUnavailable

HELP = ("I can help with your courses and results, attendance, fees, university policies, and "
        "attendance correction, fee installment and prerequisite requests.")
OTHERWISE = {"clarify": f"{HELP} What would you like to know?",
             "out_of_scope": f"I cannot help with that. {HELP}"}
REFUSED = "You do not have permission to see that."


@dataclass(frozen=True)
class ChatContext(Context):
    conversation: str  # the chat session, so a "yes" only confirms what this chat asked


class ChatState(TypedDict, total=False):
    messages: Annotated[list[dict], add]  # the conversation so far
    question: str
    steps: list[dict] | None
    otherwise: str
    results: list[dict]
    reply: dict


RUNNERS = {
    "academic": lambda context, question: academic.run(context.db, context.user, question),
    "student_records": lambda context, question: records.run(context.db, context.user, question),
    "request_management": lambda context, question: request.run(context.db, context.user, question,
                                                                context.conversation),
    "knowledge": lambda context, question: knowledge.run(question),
}


def plan_steps(state: ChatState, runtime: Runtime[ChatContext]) -> dict:
    if state["steps"] is not None:
        return {}
    context, question = runtime.context, state["question"]
    if request.is_answer(question):
        # Python, not the model, sends a yes or no to the request waiting for it.
        return {"steps": [{"agent": "request_management", "question": question}]}
    # Anything else replaces a request that was not confirmed.
    request.discard(context.user, context.conversation)
    plan = supervisor.plan(question, state.get("messages", []))
    return {"steps": [step.model_dump() for step in plan.steps], "otherwise": plan.otherwise}


def next_step(state: ChatState) -> str:
    done = len(state["results"])
    return state["steps"][done]["agent"] if done < len(state["steps"]) else "final"


def agent_node(name: str):
    def node(state: ChatState, runtime: Runtime[ChatContext]) -> dict:
        question = state["steps"][len(state["results"])]["question"]
        try:
            # A fresh context keeps the agent's own graph and checkpoints apart from this one.
            result = EmptyContext().run(RUNNERS[name], runtime.context, question)
        except ServiceUnavailable:
            raise
        except AppError as error:
            runtime.context.db.rollback()
            message = REFUSED if isinstance(error, PermissionDenied) else error.message
            result = AgentResult(status="unsupported", agent=name, intent="refused", message=message)
        return {"results": [*state["results"], result.model_dump(mode="json")]}

    return node


def final(state: ChatState) -> dict:
    results = [AgentResult.model_validate(result) for result in state["results"]]
    sources = list({(s.document_code, s.section): s for r in results for s in r.sources}.values())
    waiting = any(r.status == "needs_confirmation" for r in results)
    if not results:
        message = OTHERWISE[state.get("otherwise", "clarify")]
    elif len(results) == 1:
        message = results[0].message
    elif waiting or any(r.requires_human_review for r in results):
        message = "\n\n".join(r.message for r in results)  # what is confirmed is never reworded
    else:
        message = supervisor.combine(state["question"],
                                     [r.message.split("\n\nSources:")[0] for r in results])
        if sources:
            message += "\n\nSources: " + "; ".join(f"{s.title}, {s.section} (page {s.page})" for s in sources)
    if waiting:
        status = "needs_confirmation"
    elif all(r.status == "unsupported" for r in results):
        status = "unsupported"
    else:
        status = "partial" if any(r.status != "ok" for r in results) else "ok"
    reply = {
        "message": message, "status": status,
        "handoffs": [{"agent": r.agent, "intent": r.intent, "status": r.status} for r in results],
        "sources": [s.model_dump() for s in sources],
        "requires_human_review": any(r.requires_human_review for r in results),
        "request_ids": [r.data["request_id"] for r in results if "request_id" in r.data],
    }
    return {"reply": reply, "messages": [{"role": "user", "content": state["question"]},
                                         {"role": "assistant", "content": message}]}


def build_graph(checkpointer):
    graph = StateGraph(ChatState, context_schema=ChatContext)
    graph.add_node("supervisor", plan_steps)
    for name in RUNNERS:
        graph.add_node(name, agent_node(name))
        graph.add_edge(name, "supervisor")
    graph.add_node("final", final)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", next_step, [*RUNNERS, "final"])
    graph.add_edge("final", END)
    return graph.compile(checkpointer=checkpointer)
