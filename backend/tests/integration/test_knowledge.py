"""Retrieval quality and the knowledge endpoints. Needs Weaviate:
docker compose up -d --wait weaviate
"""

import pytest

from app.core.config import get_settings
from app.db import models as m
from app.rag import answerer, vector_store
from app.rag.ingestion import ingest
from app.rag.retriever import retrieve

# A question is answered by any of the policies listed; the handbook and FAQ repeat some facts.
ATT, EXE, FEE, INS, REF = "ACA-ATT-001", "ACA-EXE-002", "FIN-FEE-003", "FIN-INS-004", "FIN-REF-013"
REG, PRE, PRO, GRD, SEM = "ACA-REG-005", "ACA-PRE-006", "ACA-PRO-009", "ACA-GRD-007", "ACA-SEM-008"
LEA, EXM, DEP, HBK, FAQ = "ACA-LEA-012", "EXM-RUL-011", "DEP-REG-014", "STU-HBK-026", "STU-FAQ-015"
GOV = "GOV-STD-000"
ANSWERABLE = [
    # Text of the policies.
    ("What is the minimum attendance requirement?", {ATT}),
    ("How do I correct a wrong attendance entry?", {ATT}),
    ("Does approved leave count as attendance?", {ATT}),
    ("Am I eligible to sit the final exam with low attendance?", {EXE}),
    ("Can I pay my fee in installments?", {INS, FAQ}),
    ("What happens if I miss an installment?", {INS}),
    ("How can I get a fee refund if I withdraw?", {REF}),
    ("My payment is not showing on the portal", {FEE, FAQ}),
    ("What CGPA puts a student on probation?", {PRO}),
    ("What grade point is a B+?", {GRD}),
    ("Can I register for a course without its prerequisite?", {PRE, REG}),
    ("How do I add or drop a course?", {REG}),
    ("Can I use my mobile phone in the exam hall?", {EXM}),
    ("What time should I arrive for an examination?", {EXM}),
    ("Who approves curriculum changes?", {DEP}),
    ("When are final results approved?", {SEM, GRD}),
    ("How do I apply for medical leave?", {LEA}),
    ("Can the AI assistant change my grade?", {FAQ, GOV}),
    ("How do I start a student society?", {HBK}),
    ("What are the hostel gate closing hours?", {HBK}),
    ("What number do I call in an emergency on campus?", {HBK}),
    # Tables and charts.
    ("How much is the tuition fee per credit hour?", {FEE}),
    ("What share of the balance is the second installment?", {INS}),
    ("How much tuition is refunded before teaching begins?", {REF}),
    ("Which course must I pass before Operating Systems?", {PRE}),
    # Only in pictures: posters, notices, a map, a timeline, charts and diagrams.
    ("What are the library opening hours on Saturday?", {HBK}),
    ("Where is the quiet study zone?", {HBK}),
    ("What room is the IT Service Desk walk-in support in?", {HBK}),
    ("What is the name of the student Wi-Fi network?", {HBK}),
    ("When does the S1 shuttle leave the Main Gate?", {HBK}),
    ("Which block on the campus map has the computing labs?", {HBK}),
    ("What should I do before arrival at NUT?", {HBK}),
    ("How many students use the library between 12 and 14?", {HBK}),
    ("What percentage of IT questions are about passwords?", {HBK}),
    ("What percentage of students take part in clubs?", {HBK}),
    ("What happens in the eligibility decision path when records are incomplete?", {EXE}),
    ("What are the steps of the leave request workflow?", {LEA}),
    ("What are the steps of a curriculum change route?", {DEP}),
    # Found under a handbook sub-heading.
    ("In which month is the hackathon held?", {HBK}),
    ("Who do I report harassment to?", {HBK}),
    ("What is the fine for returning a library book late?", {HBK}),
]
# Off the subject: refused by retrieval, without calling Gemini.
UNANSWERABLE = [
    "What is the capital of France?", "How do I bake a chocolate cake?", "Who won the football world cup?",
    "Write a Python function to sort a list", "Tell me today's weather", "Which stocks should I buy this year?",
]
# Note: campus questions no document answers, such as the staff parking fee, do reach Gemini,
# which has to say the passages do not answer them.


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


@pytest.mark.parametrize("question,codes", ANSWERABLE)
def test_a_passage_from_the_right_policy_is_retrieved(question, codes):
    found = [passage.chunk.document_code.removeprefix("NUT-") for passage in retrieve(question)]
    assert codes & set(found), found


@pytest.mark.parametrize("question", UNANSWERABLE)
def test_uncovered_questions_return_nothing(question):
    assert retrieve(question) == []


# Missed by meaning search alone; keyword search brings the passage in.
KEYWORD_HELPED = [
    ("What time does the IT help desk close on Friday?", "12:30"),
    ("When can I see a counsellor without an appointment?", "No appointment"),
    ("Which block is the Finance counter in?", "Finance counter"),
    ("What is NUT-ACA-FRM-02?", "NUT-ACA-FRM-02"),
]


@pytest.mark.parametrize("question,fact", KEYWORD_HELPED)
def test_keyword_search_finds_exact_words(question, fact):
    assert any(fact in passage.chunk.text for passage in retrieve(question))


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
    assert "NUT-FIN-INS-004" in [p["document_code"] for p in body["passages"]]
    assert best["document_code"] in ("NUT-FIN-INS-004", "NUT-STU-FAQ-015") and best["version"] == "1.0"
    assert best["title"] and best["section"] and best["page"] > 0


def test_search_says_when_no_policy_applies(api):
    body = api.client.post("/knowledge/search", headers=api.login("student01"),
                           json={"question": "What is the capital of France?"}).json()
    assert body["found"] is False and body["passages"] == [] and "contact" in body["message"]


def test_admin_can_ingest_and_it_is_audited(api):
    response = api.client.post("/knowledge/ingest", headers=api.login("admin"))
    assert response.status_code == 200 and response.json()["documents"] == 16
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
    assert body["sources"][0]["document_code"] in ("NUT-FIN-INS-004", "NUT-STU-FAQ-015")


def test_query_refers_uncovered_questions_to_staff(api):
    body = api.client.post("/knowledge/query", headers=api.login("student01"),
                           json={"question": "What is the capital of France?"}).json()
    assert body["answered"] is False and body["sources"] == [] and "contact" in body["answer"]
