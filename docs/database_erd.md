# Database Schema

17 tables, defined in `backend/app/db/models/`. Every table has an `id` primary key (integer, except `chat_sessions`, which uses a UUID). Money and grade points use `NUMERIC`.

The database enforces the status values, the unique rules, the linked record each request type needs, and the append-only `audit_logs` table.

## 1. Relationships

```mermaid
erDiagram
    roles ||--o{ users : has
    users ||--o| students : is
    users ||--o| teachers : is
    users |o--o{ departments : heads
    departments ||--o{ students : contains
    departments ||--o{ teachers : employs
    departments ||--o{ courses : offers
    teachers ||--o{ teacher_courses : assigned
    courses ||--o{ teacher_courses : taught_in
    semesters ||--o{ teacher_courses : schedules
    students ||--o{ enrollments : registers
    courses ||--o{ enrollments : receives
    semesters ||--o{ enrollments : groups
    enrollments ||--o| results : earns
    students ||--o{ attendance : records
    courses ||--o{ attendance : tracks
    semesters ||--o{ attendance : groups
    students ||--o{ fee_vouchers : owes
    semesters ||--o{ fee_vouchers : bills
    fee_vouchers ||--o{ payments : settles
    students ||--o{ requests : submits
    requests ||--o| approvals : decided_by
    users ||--o{ approvals : reviews
    users ||--o{ audit_logs : acts
    users ||--o{ chat_sessions : owns
```

## 2. Tables

### Users and organisation

| Table | Columns | Rules |
|---|---|---|
| `roles` | name | Unique; student, teacher, hod, finance_officer, admin |
| `users` | full_name, email, password_hash, role_id, is_active, created_at | Unique email; one role per user |
| `departments` | name, code, hod_user_id (nullable) | Unique code |
| `students` | user_id, registration_number, department_id, admission_year, current_semester | Unique user_id and registration_number |
| `teachers` | user_id, department_id, designation | Unique user_id |

### Academic

| Table | Columns | Rules |
|---|---|---|
| `semesters` | name, academic_year, start_date, end_date | Unique name |
| `courses` | course_code, course_name, department_id, credit_hours, semester_number, prerequisite_course_ids (integer array) | Unique code; credit_hours > 0 |
| `teacher_courses` | teacher_id, course_id, semester_id | Unique combination |
| `enrollments` | student_id, course_id, semester_id, status, enrolled_at | Unique student, course, semester; status: registered, completed, withdrawn, incomplete |
| `results` | enrollment_id, total_marks, obtained_marks, grade, grade_points, result_status | One per enrollment; result_status: pass, fail, incomplete |
| `attendance` | student_id, course_id, semester_id, attendance_date, status, marked_by, updated_at | Unique student, course, date; status: present, absent, excused |

### Fees

| Table | Columns | Rules |
|---|---|---|
| `fee_vouchers` | student_id, semester_id, voucher_number, total_amount, due_date, status | Unique voucher_number; status: unpaid, partially_paid, paid |
| `payments` | voucher_id, amount, payment_date, payment_method, reference_number | amount > 0; unique reference_number |

### Requests, audit and chat

| Table | Columns | Rules |
|---|---|---|
| `requests` | student_id, request_type, description, request_data (JSONB), status, attendance_id, course_id, voucher_id, thread_id, created_at, updated_at | status: pending, approved, rejected |
| `approvals` | request_id, reviewer_id, decision, comments, reviewed_at | Unique request_id |
| `audit_logs` | actor_id, action, entity_type, entity_id, old_values (JSONB), new_values (JSONB), created_at | Never updated or deleted |
| `chat_sessions` | user_id, title, created_at | Visible to its owner only |

## 3. Request types

| request_type | Linked columns | request_data | Reviewer |
|---|---|---|---|
| attendance_correction | attendance_id, course_id | Requested status | Teacher or HOD |
| fee_installment | voucher_id | Installment amounts and due dates | Finance officer |
| prerequisite_exception | course_id | Missing prerequisite course | HOD |

## 4. Design notes

- A prerequisite check passes if the student completed the prerequisite **or** has an approved `prerequisite_exception` request for that course.
- PostgreSQL cannot enforce foreign keys inside `prerequisite_course_ids`, so the application validates each ID.
- Attendance percentages and outstanding balances are calculated, not stored.
- LangGraph creates its checkpoint tables in a separate PostgreSQL schema.
