# Requirements, Architecture and Roles

Source documents: the project requirements PDF (governs on conflict) and the Technical Development Blueprint.

## 1. Confirmed requirements

### Technology

| Layer | Technology |
|---|---|
| Language | Python |
| LLM | Gemini API |
| Agent orchestration | LangGraph (LangChain for integrations) |
| Backend | FastAPI with Pydantic schemas |
| Database | PostgreSQL |
| Vector database | Weaviate |
| Security | JWT and backend-enforced RBAC |
| Frontend | Streamlit |
| Deployment | Docker and Docker Compose |

### Functional scope

- **Agents:** Supervisor, Academic, Student Records, Request Management, plus a RAG Knowledge Base.
- **Workflows:** results and GPA/CGPA; attendance eligibility; fees and installment requests; attendance correction with human approval.
- **Request types:** attendance correction, fee installment, prerequisite exception.
- **RAG:** 10-15 policy documents, cited answers, referral to staff when a rule cannot be verified.
- **Calculations:** GPA, CGPA, attendance and balances are computed in Python, never by the LLM.
- **Delivery:** 25+ tests with results, README, diagrams, API documentation, five-role demo.

### Out of scope

Real ERP, payment, bank, SMS, WhatsApp or email integration; large-scale production; grade modification; timetabling; proctoring.

### Minimum seed data

30 students, 5 teachers, 1 HOD, 1 finance officer, 1 admin; 3 departments (CS, SE, IT); 10 courses with prerequisites where applicable; 2 semesters of enrollments; results, dated attendance, fee vouchers and payments.

## 2. Architecture

```mermaid
flowchart TD
    UI[Streamlit frontend] -->|HTTP + JWT| API[API and security layer]
    subgraph Backend[FastAPI application]
        API --> AG[LangGraph agents]
        API --> SV[Services]
        AG --> TL[Permission-checked tools]
        TL --> SV
        SV --> RP[Repositories]
        SV --> RAG[RAG retriever]
    end
    AG <--> LLM[Gemini API]
    RP --> PG[(PostgreSQL: records)]
    AG --> CP[(PostgreSQL: checkpoints)]
    RAG --> WV[(Weaviate: policies)]
```

Rules:

- Streamlit calls FastAPI only.
- Routes call services; services call repositories.
- Agents reach data only through tools that call the same services.
- Checkpoint tables live in a separate PostgreSQL schema.

## 3. Roles

Identity always comes from the verified JWT, never from chat text.

| Role | Can view | Can do | Limit |
|---|---|---|---|
| Student | Own profile, courses, results, attendance, fees, requests | Submit requests | Own records only |
| Teacher | Assigned courses and enrolled students | Update attendance; review corrections | Assigned courses only |
| HOD | Department students and academic summaries | Review department requests | Own department only |
| Finance Officer | Fee records | Manage fees; review installments | No academic changes |
| Admin | University-wide records | Manage users and system administration; issue vouchers and record payments; decide any request; mark attendance | University-wide; every action is audited |

## 4. Business rules

Neither source document defines these. The grade scale, the excused-absence rule the three GPA and prerequisite rules the two attendance correction rules and the request rules are approved. The scale follows the Grading Policy (NUT-ACA-GRD-007) and the absence rule the Attendance Policy (NUT-ACA-ATT-001); the Grading Policy leaves repeats and gaps to approved rules. The other rules are still proposals.

| Rule | Proposal |
|---|---|
| Grade points (minimum marks = points) | 85=4.0, 80=3.7, 75=3.3, 70=3.0, 65=2.7, 60=2.3, 55=2.0, 50=1.0, below 50=0. |
| Repeated courses | Latest graded attempt counts in the CGPA |
| Incomplete or withdrawn courses | Excluded from GPA |
| Passing a prerequisite | Grade D (50 marks) or better, or an approved exception |
| GPA rounding | Two decimals, halves rounded up. A failed course counts with zero points |
| Attendance | 75% per course. Excused classes stay in the classes held, do not count as attended and are shown separately |
| Installments | 2 to 3, requested before the voucher's due date, together equal to the amount owed. Without a proposed schedule: equal parts, monthly from the current due date |
| Fee records | Vouchers and payments are only added. A payment cannot exceed the amount owed (excess falls under the Fee Refund Policy) |
| Installment approval | The proposed installments must still equal the amount owed |
| Changing a corrected class | After an approved correction, only the HOD of the student's department or an admin can change it |
| Duplicate requests | One pending request per attendance entry, voucher or course |
| Requests by chat | Submitted only after the student replies yes |
| Rejecting a request | Needs a comment |
| Attendance correction deadline | Five working days (Monday to Friday) counted from the date the attendance was marked |
| Approvers | Attendance: assigned teacher or department HOD. Installment: finance officer. Prerequisite: HOD of the course's department. An admin may decide any of them |
| Retrieval threshold | Tuned on answerable and unanswerable test questions |

With one seeded HOD, HOD review works for one department only. Seed the demo exception requests in that department.
