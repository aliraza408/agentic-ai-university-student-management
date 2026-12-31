# AI-Powered University Student Management System

A simulated university services platform. Students and staff use a chat interface; a LangGraph Supervisor coordinates specialist agents that read university records and policy documents, and submit selected requests for human review.

> **Status:** the database, sample data, login, role permissions, cited policy answers, attendance, requests and the Student Records, Academic and Request Management agents are ready. Teachers and HODs approve attendance corrections. The Supervisor answers all of this through one chat with memory. The Streamlit app has screens for all five roles. Docker packaging is not written yet.

## Features (planned)

- Results, registered courses, semester GPA and CGPA
- Attendance and examination eligibility
- Fee status and installment requests
- Attendance correction with teacher or HOD approval
- Policy answers with source references
- Role-based access for Student, Teacher, HOD, Finance Officer and Admin

## Technology

| Layer | Technology |
|---|---|
| Language and LLM | Python, Gemini API |
| Agent orchestration | LangGraph, LangChain for integrations |
| Backend | FastAPI, Pydantic |
| Database | PostgreSQL |
| Vector database | Weaviate |
| Security | JWT, backend-enforced RBAC |
| Frontend | Streamlit |
| Deployment | Docker, Docker Compose |

## Agents

| Agent | Responsibility |
|---|---|
| Supervisor | Routes requests and combines results |
| Academic | Courses, results, prerequisites, GPA and CGPA |
| Student Records | Profile, attendance and fees |
| Request Management | Creates and tracks requests |

## Project structure

```text
backend/            FastAPI, agents, RAG, database, tests
frontend/           Streamlit app
policy_documents/   Source files for the knowledge base
backend/data/       Saved readings of the pictures in those documents
docs/               Design documents
```

## Configuration

Create your local environment file, then set the passwords, the JWT secret, `GEMINI_API_KEY` and `GEMINI_MODEL`.

```powershell
Copy-Item .env.example .env
```

## Database setup

Requires Python, and either Docker Desktop or a local PostgreSQL. Run from the project root, after creating `.env`.

With a local PostgreSQL, create an empty database, set `DATABASE_URL` in `.env` to it (usually port 5432) and skip the first command.

```powershell
docker compose up -d --wait postgres
```

```powershell
python -m venv backend/.venv
```

```powershell
backend/.venv/Scripts/python -m pip install -r backend/requirements-dev.txt
```

```powershell
backend/.venv/Scripts/alembic -c backend/alembic.ini upgrade head
```

The Docker database listens on port 5433. To run the tests, from `backend/`:

```powershell
.venv/Scripts/python -m pytest
```

## Sample data

Set `SEED_USER_PASSWORD` in `.env`, then run from `backend/`:

```powershell
.venv/Scripts/python -m scripts.seed_database
```

It can be run again without creating duplicates. Every sample user has that password.

| Role | Email |
|---|---|
| Students | `student01@university.test` to `student30@university.test` |
| Teachers | `teacher1@university.test` to `teacher5@university.test` |
| HOD (Computer Science) | `hod.cs@university.test` |
| Finance officer | `finance@university.test` |
| Admin | `admin@university.test` |

## Policy knowledge base

Start Weaviate, then index the documents from `backend/`. The embedding model is downloaded on first use.

```powershell
docker compose up -d --wait weaviate
```

```powershell
.venv/Scripts/python -m scripts.ingest_documents
```

The tests also need Weaviate running. See [docs/knowledge_base.md](docs/knowledge_base.md).

## API usage

Set `JWT_SECRET_KEY` in `.env` to a random value of 32 or more characters, then run from `backend/`:

```powershell
.venv/Scripts/python -m uvicorn app.main:app --reload
```

See [docs/api.md](docs/api.md) for sign-in and endpoints.

## Web app

With the API running, install the frontend once and start it from the project root:

```powershell
python -m venv frontend/.venv
```

```powershell
frontend/.venv/Scripts/python -m pip install -r frontend/requirements.txt
```

```powershell
frontend/.venv/Scripts/python -m streamlit run frontend/app.py
```

It opens on http://localhost:8501 and calls the API at `API_BASE_URL` (default `http://127.0.0.1:8000`). Sign in with a sample account. Reloading the browser page signs you out.

Screen tests need a running API with the sample data, and `pytest` in the frontend environment. Set `TEST_PASSWORD` to the sample password, then run `pytest frontend/tests`. Without it they are skipped.

## Documentation

- [Requirements, architecture and roles](docs/architecture.md)
- [LangGraph flow](docs/agent_workflow.md)
- [Database schema](docs/database_erd.md)
- [Policy knowledge base](docs/knowledge_base.md)
