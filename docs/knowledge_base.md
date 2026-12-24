# Policy knowledge base

Fifteen policy documents in `policy_documents/` are indexed in Weaviate and searched by meaning. All of them are fictional sample data for the "National University of Technology".

## Pipeline

| Step | Module (`backend/app/rag/`) | What it does |
|---|---|---|
| Load | `loader.py` | Extracts text per page with pypdf; reads document code, title and version |
| Read visuals | `image_text.py` | Gemini reads every embedded picture (notices, tables, charts, diagrams, photos, logos), diagrams and charts drawn into a page, and scanned pages |
| Chunk | `chunker.py` | Splits by section, keeping bullets and table rows whole, at most 120 words |
| Embed | `embeddings.py` | `sentence-transformers/all-MiniLM-L6-v2`, run locally (downloaded on first use) |
| Store | `vector_store.py` | Weaviate collection `PolicyChunk`, cosine distance, vectors supplied by the backend |
| Retrieve | `retriever.py` | Up to 4 passages with similarity of at least 0.38 |
| Answer | `answerer.py` | Gemini writes an answer from those passages only and names the ones it used |

Each passage carries the title, document code, version, section, page and file name, so answers can cite it. The page is where the section starts.

Administrative wording repeated in every document (governance, system notes, records and audit, revision history) is not indexed.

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

`POST /knowledge/query` returns the answer and the passages it cites. The user is referred to staff when no passage passes the threshold (Gemini is not called), when Gemini reports that the passages do not answer the question, or when its answer cites none of them. A failed Gemini call returns 503.

Gemini receives the question and the retrieved passages, never student records. Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. An environment variable of the same name overrides `.env`, so remove any old one.

Checked by hand with `gemini-3.1-flash-lite`: an instruction planted in a question was not followed, and the two different tuition figures were both reported.

## Retrieval threshold

Measured on the 24 answerable and 10 unanswerable questions in `tests/integration/test_knowledge.py`:

| Measure | Result |
|---|---|
| Best passage comes from an expected policy | 24 of 24 |
| Lowest score for an answerable question (first 18) | 0.394 |
| Highest score for an unanswerable question (photos excluded) | 0.371 |

The threshold, 0.38, sits in that narrow gap. Questions phrased very differently from the documents may fall below it, so the Knowledge Base then refers the user to staff. Adding documents or changing the model means measuring again.

## Known limits

- Photo and logo descriptions are returned only when the question mentions a photo, picture, image or logo.
- Readings are Gemini's and can be wrong. Text cut off inside a picture stays cut off, as in the handbook's workflow diagram.
- A document without the usual headings is split page by page, so its citations name pages, not sections.
- Automated tests use a stand-in for Gemini, so they do not measure the wording of real answers.

## Differences between the documents and the current design

These must be settled before GPA and attendance calculations are built.

| Topic | Policy documents | Current code or proposal |
|---|---|---|
| Marks 50-54 | No grade is given, so policy search cannot answer for this range | `core/grading.py` gives D (1.0); add it to the Grading Policy |
| Excused absence | Not removed from sessions held unless a regulation says so | Proposed: not counted as held |
| Tuition amount | 15,000 per credit hour (Fee Payment Policy); 45,000 per semester (Student Handbook) | Sample vouchers are 85,000 |
