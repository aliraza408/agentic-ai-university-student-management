# LangGraph Flow

There are two graphs: a chat graph and a separate approval graph.

## 1. Agents

| Agent | Responsibility |
|---|---|
| Supervisor | Classifies intent, plans ordered steps, combines results |
| Academic | Courses, results, prerequisites, GPA and CGPA |
| Student Records | Profile, attendance, fees, eligibility |
| Request Management | Creates and tracks the three request types |
| Knowledge Base | Retrieval step (not a separate agent): cited policy passages |

## 2. Chat graph

```mermaid
flowchart TD
    S([Start]) --> SUP[Supervisor]
    SUP <--> ACA[Academic]
    SUP <--> REC[Student Records]
    SUP <--> REQ[Request Management]
    SUP <--> KB[Knowledge Base]
    SUP --> FIN[Final response]
    FIN --> E([End])
```

The Supervisor regains control after every step, so one question can use two specialists.

### Routing

| Intent | Steps |
|---|---|
| Results, courses, GPA, CGPA, prerequisites | Academic |
| Attendance | Student Records |
| Exam eligibility | Student Records, then Knowledge Base |
| Fee balance and deadlines | Student Records, then Knowledge Base if payment rules are asked |
| Attendance correction, installment, exception, request status | Request Management |
| Policy question | Knowledge Base |
| Unclear or out of scope | Final response asks to clarify or declines |

The Gemini model returns a structured intent. Code validates it against this fixed list.

### Handoff contract

Each step returns a validated object with: `status`, `agent`, `intent`, `data`, `message`, `sources`, `requires_human_review`.

### Student Records Agent

A small graph of its own: `choose` (Gemini picks the intent from the question alone), then one node per intent, which reads through a tool, checks permission and calculates the figures, then `write`, where Gemini words the reply from those records and the related policy passages, following `agents/prompts/records_answer.md`. Intents: profile, courses, attendance, fees, payments, exam eligibility, unsupported. Eligibility covers attendance only and cites the attendance and examination policies.

### Academic Agent

The same shape of graph. Intents: courses, results, GPA, prerequisite, unsupported. GPA, CGPA and the prerequisite decision are calculated in Python. Sample tables and the probation policy are not passed to the writer.

Both agents are built from `agents/common.py`.

### Request Management Agent

`choose` (Gemini picks the request type and details) → `prepare` (rules checked, nothing written) → `confirm` (`interrupt()`) → `submit` (rules checked again, saved as pending). Python reads the yes or no. The paused thread belongs to the signed-in student. Status questions are answered by Gemini from the student's own requests.

### State

`messages`, `intent`, `pending_steps`, `step_results`, `final_response`, `request_id`, `error`.

User ID and role are passed in by FastAPI from the JWT. The model cannot set or change them.

## 3. Approval graph (attendance correction)

The request service creates the pending request first (from chat or the REST API). The approval graph then starts with thread ID `attendance-request-{request_id}`, stored in `requests.thread_id`.

```mermaid
flowchart TD
    S([Start]) --> L[Load pending request]
    L --> H{{"Human review: interrupt()"}}
    H --> D{Decision}
    D -->|Approve| V[Revalidate reviewer and record]
    D -->|Reject| R[Mark rejected, no record change]
    V -->|Valid| A[Update attendance in one transaction]
    V -->|Invalid| H
    A --> AU[Audit log and status]
    R --> AU
    AU --> E([End])
```

### Safety rules

- Only the assigned teacher or the department HOD can resume the graph.
- Reviewer scope is checked when the decision is submitted and again before the write.
- If revalidation fails, the request stays pending and nothing changes.
- LangGraph reruns an interrupted node on resume, so the interrupt node writes nothing.
- A repeated or concurrent decision must not apply twice (one approval per request).
- The checkpointer is PostgreSQL-backed, so a pause survives a restart.
- The chat session stays usable while a request is pending.

## 4. Other request types

Fee installment and prerequisite exception requests are reviewed through the API without an interrupt. Both write to `approvals` and `audit_logs`.
