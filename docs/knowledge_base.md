# Policy knowledge base

Sixteen policy documents in `policy_documents/` are indexed in Weaviate and searched by meaning. All of them are fictional sample data for the "National University of Technology".

## Pipeline

| Step | Module (`backend/app/rag/`) | What it does |
|---|---|---|
| Load | `loader.py` | Extracts text per page with pypdf and notes which lines are headings; reads document code, title and version |
| Read visuals | `image_text.py` | Gemini reads every embedded picture (notices, tables, charts, diagrams, photos, logos), diagrams and charts drawn into a page, and scanned pages |
| Chunk | `chunker.py` | Splits by heading (handbook pages by footer and sub-heading), keeping bullets and table rows whole, at most 120 words |
| Embed | `embeddings.py` | `sentence-transformers/all-MiniLM-L6-v2`, run locally (downloaded on first use) |
| Store | `vector_store.py` | Weaviate collection `PolicyChunk`, cosine distance, vectors supplied by the backend |
| Retrieve | `retriever.py` | Answers only if the best passage scores at least 0.38; then up to 4 passages of at least 0.30, plus what was read from pictures on their pages |
| Answer | `answerer.py` | Gemini writes an answer from those passages only and names the ones it used |

Each passage carries the title, document code, version, section, page and file name, so answers can cite it. The page is where the section starts.

Page headers and footers, "See also" lists and the table of contents are not indexed. A chart's own text comes out jumbled, so Gemini's reading of the chart replaces it.

## Using it

From the project root:

```powershell
docker compose up -d --wait weaviate
```

From `backend/`:

```powershell
.venv/Scripts/python -m scripts.ingest_documents
```

Ingestion rebuilds the collection, so run it again after any document changes. New pictures and pages are sent to Gemini once, and the results are saved in `policy_documents/image_text.json`. A new document makes one request for each drawn page and picture, so it can take several minutes. Check new readings against the document.

## Answers

`POST /knowledge/query` returns the answer and the passages it cites. The user is referred to staff when no passage reaches 0.38 (Gemini is not called), when Gemini reports that the passages do not answer the question, or when its answer cites none of them. A failed Gemini call returns 503.

Gemini receives the question and the retrieved passages, never student records. Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. An environment variable of the same name overrides `.env`, so remove any old one.

Checked by hand with `gemini-3.1-flash-lite`: 44 questions, including values found only in posters, notices, a map and charts, were answered correctly or referred to staff as expected, and an instruction planted in a question was not followed. Of 16 further questions not used while tuning, 13 were handled correctly; the other 3 are under Known limits.

## Retrieval threshold

Measured on the 41 answerable and 10 unanswerable questions in `tests/integration/test_knowledge.py`:

| Measure | Result |
|---|---|
| A retrieved passage comes from an expected policy | 41 of 41 |
| The best passage comes from an expected policy | 35 of 41 |
| Lowest score for an answerable question | 0.383 |
| Highest score for an unanswerable question | 0.354 |

The margin around 0.38 is narrow. A question on a covered subject, such as the hostel room rent, passes the threshold even though no passage gives the answer; Gemini then refers the user to staff. Adding documents or changing the model means measuring again.

## Known limits

- Photo and logo descriptions are returned only when the question mentions a photo, picture, image or logo.
- Readings are Gemini's and can be wrong.
- A document without headings is split page by page, so its citations name pages, not sections.
- Short or differently worded questions can miss the passage that holds the answer, and are then referred to staff. Seen with "What time does the IT help desk close on Friday?", "When can I see a counsellor without an appointment?" and "Which block is the Finance counter in?". Combining keyword search with meaning search is the likely remedy.
- Automated tests use a stand-in for Gemini, so they do not measure the wording of real answers.

## Differences between the documents and the current design

These must be settled before the attendance calculations and request workflows are built.

| Topic | Policy documents | Current proposal |
|---|---|---|
| Excused absence | Not removed from sessions held unless a regulation requires it | Not counted as held |
| Attendance correction approver | The instructor, otherwise the program coordinator | Assigned teacher or department HOD |
| Attendance correction deadline | Within five working days of identifying the error | No limit |
