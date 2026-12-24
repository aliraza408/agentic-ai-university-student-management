# Policy knowledge base

Fifteen policy documents in `policy_documents/` are indexed in Weaviate and searched by meaning. All of them are fictional sample data for the "National University of Technology".

## Pipeline

| Step | Module (`backend/app/rag/`) | What it does |
|---|---|---|
| Load | `loader.py` | Extracts text per page with pypdf; reads document code, title and version |
| Read pictures | `image_text.py` | Gemini transcribes written notices held as pictures; photos, logos and charts are skipped |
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

Ingestion rebuilds the collection, so run it again after any document changes. A new picture needs Gemini once; the result is saved in `policy_documents/image_text.json`. Check new transcriptions there against the picture.

## Answers

`POST /knowledge/query` returns the answer and the passages it cites. The user is referred to staff when no passage passes the threshold (Gemini is not called), when Gemini reports that the passages do not answer the question, or when its answer cites none of them. A failed Gemini call returns 503.

Gemini receives the question and the retrieved passages, never student records. Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. An environment variable of the same name overrides `.env`, so remove any old one.

Checked by hand with `gemini-3.1-flash-lite`: an instruction planted in a question was not followed, and the two different tuition figures were both reported.

## Retrieval threshold

Measured on the 21 answerable and 10 unanswerable questions in `tests/integration/test_knowledge.py`:

| Measure | Result |
|---|---|
| Best passage comes from an expected policy | 21 of 21 |
| Lowest score for an answerable question | 0.394 |
| Highest score for an unanswerable question | 0.371 |

The threshold, 0.38, sits in that narrow gap. Questions phrased very differently from the documents may fall below it, so the Knowledge Base then refers the user to staff. Adding documents or changing the model means measuring again.

## Known limits

- Only written notices in pictures are read. Charts and process diagrams are not. The handbook's library notice is the one notice found.
- Automated tests use a stand-in for Gemini, so they do not measure the wording of real answers.

## Differences between the documents and the current design

These must be settled before GPA and attendance calculations are built.

| Topic | Policy documents | Current code or proposal |
|---|---|---|
| Marks 50-54 | No grade is given, so policy search cannot answer for this range | `core/grading.py` gives D (1.0); add it to the Grading Policy |
| Excused absence | Not removed from sessions held unless a regulation says so | Proposed: not counted as held |
| Tuition amount | 15,000 per credit hour (Fee Payment Policy); 45,000 per semester (Student Handbook) | Sample vouchers are 85,000 |
