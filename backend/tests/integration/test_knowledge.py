"""Retrieval quality and the knowledge endpoints. Needs Weaviate:
docker compose up -d --wait weaviate
"""

import pytest

from app.core.config import get_settings
from app.db import models as m
from app.rag import answerer, vector_store
from app.rag.ingestion import ingest
from app.rag.retriever import retrieve

ANSWERABLE = [
    ("What is the minimum attendance requirement?", "NUT-ACA-ATT-001"),
    ("How do I correct a wrong attendance entry?", "NUT-ACA-ATT-001"),
    ("Does approved leave count as attendance?", "NUT-ACA-LEA-012"),
    ("Am I eligible to sit the final exam with low attendance?", "NUT-ACA-EXE-002"),
    ("Can I pay my fee in installments?", "NUT-FIN-INS-004"),
    ("What happens if I miss an installment?", "NUT-FIN-INS-004"),
    ("How can I get a fee refund if I withdraw?", "NUT-FIN-REF-013"),
    ("My payment is not showing on the portal", "NUT-FIN-FEE-003"),
    ("What CGPA puts a student on probation?", "NUT-ACA-PRO-009"),
    ("What grade point is a B+?", "NUT-ACA-GRD-007"),
    ("Can I register for a course without its prerequisite?", "NUT-ACA-REG-005"),
    ("How do I add or drop a course?", "NUT-ACA-REG-005"),
    ("Can I use my mobile phone in the exam hall?", "NUT-EXM-RUL-011"),
    ("What time should I arrive for an examination?", "NUT-EXM-RUL-011"),
    ("Who approves curriculum changes?", "NUT-DEP-REG-014"),
    ("When are results published after the semester?", "NUT-ACA-SEM-008"),
    ("How do I start a student society?", "NUT-STU-HBK-010"),
    ("How do I request a disability accommodation?", "NUT-STU-HBK-010"),
    # Answered only by the library notice, which the handbook holds as a picture.
    ("What are the library opening hours?", "NUT-STU-HBK-010"),
    ("When does the library close on Friday?", "NUT-STU-HBK-010"),
    ("Where is the quiet study zone?", "NUT-STU-HBK-010"),
    # Read from a chart, a process diagram and a photograph.
    ("What percentage is shown for study support in the student success chart?", "NUT-STU-HBK-010"),
    ("What are the steps in the request management workflow?", "NUT-STU-HBK-010"),
    ("Is there a photo of students working on a robot?", "NUT-DEP-REG-014"),
]
UNANSWERABLE = [
    "What is the capital of France?", "How do I bake a chocolate cake?", "Who won the football world cup?",
    "Write a Python function to sort a list", "What is the hostel room rent?",
    "Does the university offer a PhD in medicine?", "What bus routes serve the campus?",
    "What is the parking fee for staff cars?", "Tell me today's weather",
    "Can I bring my pet dog to the dormitory?",
]


@pytest.fixture(scope="module", autouse=True)
def index():
    """A separate collection, so tests never touch the one the app uses."""
    patch = pytest.MonkeyPatch()
    patch.setattr(get_settings(), "weaviate_collection", "PolicyChunkTest")
    counts = ingest()
    yield counts
    with vector_store.connect() as client:
        client.collections.delete("PolicyChunkTest")
    patch.undo()


@pytest.mark.parametrize("question,code", ANSWERABLE)
def test_the_best_passage_comes_from_the_right_policy(question, code):
    assert retrieve(question)[0].chunk.document_code == code


@pytest.mark.parametrize("question", UNANSWERABLE)
def test_uncovered_questions_return_nothing(question):
    assert retrieve(question) == []


def test_ingesting_again_does_not_duplicate_passages(index):
    assert ingest() == index
    with vector_store.connect() as client:
        stored = client.collections.get("PolicyChunkTest").aggregate.over_all(total_count=True).total_count
    assert stored == sum(index.values())


def test_search_cites_its_source(api):
    response = api.client.post("/knowledge/search", headers=api.login("student01"),
                               json={"question": "Can I pay my fee in installments?"})
    body = response.json()
    assert response.status_code == 200 and body["found"]
    best = body["passages"][0]
    assert best["document_code"] == "NUT-FIN-INS-004" and best["version"] == "3.0"
    assert best["title"] and best["section"] and best["page"] > 0


def test_search_says_when_no_policy_applies(api):
    body = api.client.post("/knowledge/search", headers=api.login("student01"),
                           json={"question": "What is the capital of France?"}).json()
    assert body["found"] is False and body["passages"] == [] and "contact" in body["message"]


def test_admin_can_ingest_and_it_is_audited(api):
    response = api.client.post("/knowledge/ingest", headers=api.login("admin"))
    assert response.status_code == 200 and response.json()["documents"] == 15
    assert api.find(m.AuditLog, action="ingest").new_values == response.json()


class CitesFirstPassage:
    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        return answerer.Draft(answered=True, answer="See the policy.", sources=[1])


def test_query_answers_with_its_source(api, monkeypatch):
    monkeypatch.setattr(answerer, "get_llm", CitesFirstPassage)
    body = api.client.post("/knowledge/query", headers=api.login("student01"),
                           json={"question": "Can I pay my fee in installments?"}).json()
    assert body["answered"] and body["answer"] == "See the policy."
    assert [source["document_code"] for source in body["sources"]] == ["NUT-FIN-INS-004"]


def test_query_refers_uncovered_questions_to_staff(api):
    body = api.client.post("/knowledge/query", headers=api.login("student01"),
                           json={"question": "What is the capital of France?"}).json()
    assert body["answered"] is False and body["sources"] == [] and "contact" in body["answer"]
