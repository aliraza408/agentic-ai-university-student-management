"""The policy Knowledge Base as one step of a chat: a cited answer, or a referral to staff."""

from app.agents.contracts import AgentResult, Source
from app.services import knowledge_service


def run(question: str) -> AgentResult:
    answer = knowledge_service.query(question)
    if answer is None:
        return AgentResult(status="unsupported", agent="knowledge", intent="policy",
                           message=knowledge_service.NOT_FOUND_MESSAGE)
    sources = [Source(title=p.chunk.title, document_code=p.chunk.document_code, section=p.chunk.section,
                      page=p.chunk.page) for p in answer.passages]
    cited = "; ".join(f"{s.title}, {s.section} (page {s.page})" for s in sources)
    return AgentResult(status="ok", agent="knowledge", intent="policy",
                       message=f"{answer.text}\n\nSources: {cited}", sources=sources)
