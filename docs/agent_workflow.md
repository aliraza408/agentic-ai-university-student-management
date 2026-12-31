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

The Supervisor regains control after every step, so one question can use two specialists. The graph is `agents/graphs/chat_graph.py`.

### Routing

Gemini returns a structured plan: a list of steps, each naming an agent and the request written so it can be understood on its own (`agents/prompts/supervisor.md`). Code accepts only the four agents, one step each.

| Message | Steps |
|---|---|
| Results, courses, GPA, CGPA, prerequisites | Academic |
| Attendance, exam eligibility, fees (they quote policy themselves) | Student Records |
| Attendance correction, installment, exception, request status | Request Management, always last |
| Policy question | Knowledge Base |
| Greeting or unclear; out of scope | None: a fixed reply asks what is needed, or declines |

One result is passed on unchanged. Gemini joins two or more, except when one asks for confirmation or reports a submitted request, which is never reworded.

### Memory and confirmation

The conversation is kept by the checkpointer on thread `chat-{session_id}`, and the Supervisor reads the last ten messages, so a later message can supply a missing detail.

A plain yes or no is recognised by Python from the user's own words and goes to the request waiting in that chat. A "yes" planned by the model is discarded. Any other message drops an unconfirmed request.

### Handoff contract

Each step returns a validated object with: `status`, `agent`, `intent`, `data`, `message`, `sources`, `requires_human_review`. The chat reply lists these handoffs.

### Student Records Agent

A small graph of its own: `choose` (Gemini picks the intent from the question alone), then one node per intent, which reads through a tool, checks permission and calculates the figures, then `write`, where Gemini words the reply from those records and the related policy passages, following `agents/prompts/records_answer.md`. Intents: profile, courses, attendance, fees, payments, exam eligibility, unsupported. Eligibility covers attendance only and cites the attendance and examination policies.

### Academic Agent

The same shape of graph. Intents: courses, results, GPA, prerequisite, unsupported. GPA, CGPA and the prerequisite decision are calculated in Python. Sample tables and the probation policy are not passed to the writer.

Both agents are built from `agents/common.py`.

### Request Management Agent

`choose` (Gemini picks the request type and details) → `prepare` (rules checked, nothing written) → `confirm` (`interrupt()`) → `submit` (rules checked again, saved as pending). Python reads the yes or no. The paused thread belongs to the signed-in student. Status questions are answered by Gemini from the student's own requests.

### State

Chat graph: `messages`, `question`, `steps`, `otherwise`, `results`, `reply`.

User ID and role are passed in by FastAPI from the JWT. The model cannot set or change them.

## 3. Approval graph (attendance correction)

The request service saves the pending request first (from chat or the REST API). The approval graph (`agents/graphs/approval_graph.py`) then pauses it on thread `attendance-request-{request_id}`, stored in `requests.thread_id`. The reviewer resumes it through `POST /requests/{id}/decision`.

```mermaid
flowchart TD
    S([Start]) --> H{{"human_review: interrupt()"}}
    H -->|teacher or HOD decides| A["apply_decision: check again"]
    A -->|Approve| C[Correct attendance, save decision, audit]
    A -->|Reject| R[Save decision and audit, no record change]
    C --> E([End])
    R --> E
```

### Safety rules

- Only the assigned teacher, the department HOD or an admin can resume the graph. The reviewer comes from their login.
- The reviewer and the request are checked before the graph resumes and again, with the request locked, before writing. A refused decision leaves the pause in place.
- The attendance change, request status, approval and audit entries are saved in one transaction.
- If the class already shows the requested status, approval records the decision and changes nothing.
- LangGraph reruns an interrupted node on resume, so `human_review` writes nothing.
- A request cannot be decided twice.
- After an approval, only the HOD or an admin can change that class.
- The checkpointer is PostgreSQL-backed, so a pause survives a restart. If a pause is missing or an attempt failed, it is created again at the next decision.
- The chat session stays usable while a request is pending.

## 4. Other request types

Fee installment and prerequisite exception requests are reviewed through the API without an interrupt. Both write to `approvals` and `audit_logs`.
