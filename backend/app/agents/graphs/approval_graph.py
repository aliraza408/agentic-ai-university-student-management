"""Human review of an attendance correction.

human_review:   the graph pauses until a teacher or HOD decides. It writes nothing,
                because LangGraph runs it again on resume.
apply_decision: the request service checks the reviewer and the request again, then writes the
                decision, the attendance change and the audit entries in one transaction.

The reviewer comes from the login of whoever resumes the graph, never from the resumed values.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from app.agents.common import Context
from app.services import request_service


class ApprovalState(TypedDict, total=False):
    request_id: int
    decision: str
    comments: str | None


def human_review(state: ApprovalState) -> dict:
    return interrupt({"request_id": state["request_id"]})


def apply_decision(state: ApprovalState, runtime: Runtime[Context]) -> dict:
    context = runtime.context
    request_service.decide(context.db, context.user, state["request_id"], state["decision"], state["comments"])
    return {}


def build_graph(checkpointer):
    graph = StateGraph(ApprovalState, context_schema=Context)
    graph.add_node("human_review", human_review)
    graph.add_node("apply_decision", apply_decision)
    graph.add_edge(START, "human_review")
    graph.add_edge("human_review", "apply_decision")
    graph.add_edge("apply_decision", END)
    return graph.compile(checkpointer=checkpointer)
