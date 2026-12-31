# API

Run from `backend/`:

```powershell
.venv/Scripts/python -m uvicorn app.main:app --reload
```

Interactive documentation is at `http://127.0.0.1:8000/docs`.

## Signing in

`POST /auth/login` with `{"email": "...", "password": "..."}` returns `access_token`. Send it on every other request as `Authorization: Bearer <token>`. In the interactive documentation, paste it into **Authorize**.

Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (30). The token holds only the user ID; role and scope are read from the database on each request, so deactivating a user takes effect at once.

## Endpoints

| Method and path | Who may call it |
|---|---|
| `GET /health` | Anyone |
| `POST /auth/login` | Anyone |
| `GET /auth/me` (includes the user's department, and a student's ID) | Any signed-in user |
| `GET /users` (`?role=`, with each user's role details), `POST /users`, `PATCH /users/{id}` | Admin |
| `GET /admin/dashboard` (users, students, courses, pending requests and fee totals) | Admin |
| `GET /departments`, `/semesters`, `/courses` (`?department_id=`) | Any signed-in user |
| `GET /students/me`, `/students/me/results`, `/students/me/fees`, `/students/me/payments`, `/students/me/gpa`, `/students/me/prerequisites/{course_code}` | Student |
| `GET /students/{id}`, `/students/{id}/results`, `/students/{id}/gpa`, `/students/{id}/prerequisites/{course_code}` | That student, HOD of their department, admin |
| `GET /students/{id}/fees`, `/students/{id}/payments` | That student, finance officer, admin |
| `GET /fee-vouchers` (`?outstanding_only=true`), `/fee-students` (who a voucher can be issued to) | Finance officer, admin |
| `POST /students/{id}/fee-vouchers`, `/fee-vouchers/{voucher_number}/payments` | Finance officer, admin |
| `GET /students/me/attendance`, `/students/me/attendance/classes` (`?course_code=`) | Student |
| `GET /students/{id}/attendance/classes` (class by class) | As `/students/{id}/attendance` |
| `GET /courses/{id}/attendance?date=` (class list with that day's marks) | Assigned teacher, HOD of the course's department, admin |
| `GET /students/{id}/attendance` | That student, HOD of their department, admin; a teacher, for the courses they teach |
| `PUT /courses/{id}/attendance` | The assigned teacher, admin; after an approved correction, only the student's HOD or an admin can change that class |
| `POST /requests/attendance-correction`, `/requests/fee-installment`, `/requests/prerequisite-exception` | Student |
| `GET /requests`, `/requests/{id}` | The student; the finance officer (installments), HOD (their department), teacher (corrections on their courses), admin (all) |
| `POST /requests/{id}/decision` | Finance officer (installments), HOD of the course's department (exceptions), the course's teacher or the student's HOD (attendance corrections), admin (any request) |
| `GET /courses/mine` | Teacher |
| `GET /courses/{id}/students` | Assigned teacher, HOD of the course's department, admin |
| `GET /departments/{id}/students`, `/departments/{id}/academic-summary` | HOD of that department, admin |
| `POST /knowledge/query` (cited answer), `POST /knowledge/search` (passages only) | Any signed-in user |
| `POST /knowledge/ingest` | Admin |
| `POST /chat/sessions`, `GET /chat/sessions` | Any signed-in user |
| `GET /chat/sessions/{id}/messages`, `POST /chat/sessions/{id}/messages` | The chat's owner only |
| `POST /agents/requests/query` | Student |
| `POST /agents/student-records/query`, `POST /agents/academic/query` | Any signed-in user, within the same rules as the record endpoints |

## Fee management

Vouchers and payments are only added, never edited or deleted, and recording a payment is a simulation: no money moves. A payment cannot exceed the amount owed or be dated in the future, and its reference number must be new. The voucher becomes `partially_paid` or `paid`, and both actions are written to the audit log. Finance cannot approve an installment plan that no longer adds up to the amount owed.

## Department summary

For each student: CGPA, credit hours, failed courses, registered courses below the attendance minimum and pending academic requests, with totals for the department. Fee records and installment requests are left out.

## Chat

`POST /chat/sessions` returns the chat's `id`. Send messages to `POST /chat/sessions/{id}/messages` with `{"message": "What is my CGPA and do I owe any fee?"}`. The reply has `message`, `status`, `handoffs` (the agents used), `sources` and `requires_human_review`. The chat remembers earlier messages, and a request is submitted only after you reply `yes` in the same chat. The `/agents/...` endpoints below ask one agent directly, without memory.

## Student Records Agent

`POST /agents/student-records/query` with `{"question": "What is my attendance?"}` covers profile, registered courses, attendance, fees, payments made and examination eligibility by attendance. Staff name the student by registration number, for example `attendance of FA25-CS-001`. The reply has `status`, `intent`, `message`, `data` and `sources`.

Gemini first receives only the question, to choose what to look up. The records are read through permission-checked services, and figures are calculated by the backend. Gemini then receives the question, those records and the related policy passages, and writes the message. The records therefore leave the server, which is acceptable for this simulated data; real student data would need the university's approval. The written message is not checked against the figures; `data` holds the calculated values. It changes nothing.

This endpoint lets the agent be tried on its own; chat will reach it through the Supervisor.

## Academic Agent

`POST /agents/academic/query` with `{"question": "What is my CGPA?"}` covers registered courses, results, GPA and CGPA, and whether a course's prerequisites are met. It works like the Student Records Agent: the figures are calculated by the backend and Gemini writes the reply from them. It changes nothing.

## Request Management Agent

`POST /agents/requests/query` with `{"question": "I want to pay my fee in 3 installments"}`. The reply has status `needs_confirmation` and says what will be submitted; send `{"question": "yes"}` to submit it or `{"question": "no"}` to cancel. A new message replaces an unconfirmed request. Details that are missing must be sent again in one message, because earlier messages are not remembered yet.

The pause is a LangGraph `interrupt()` saved in PostgreSQL (schema `langgraph`, created at startup). The rules are checked again after "yes". A submitted attendance correction then waits for its teacher or HOD (see below).

## Deciding a request

`POST /requests/{id}/decision` with `{"decision": "approved", "comments": "Found on the register"}`. Rejection needs a comment. Approving an attendance correction resumes the paused approval graph and updates the class; rejecting changes no record.

## Errors

| Status | Meaning |
|---|---|
| 401 | Missing, invalid or expired token, wrong login, or inactive account |
| 403 | Signed in but not allowed. Returned for unknown IDs too, unless you are allowed to see them |
| 404 | Record does not exist |
| 409 | Conflicts with existing data, or a request is already pending |
| 422 | Request body failed validation, or a business rule does not allow it |
| 503 | Weaviate or Gemini is unavailable, or the documents are not ingested |
