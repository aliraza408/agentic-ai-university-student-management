# Policy knowledge base

Sixteen policy documents in `policy_documents/` are indexed in Weaviate and searched by meaning and by keyword. All of them are fictional sample data for the "National University of Technology".

## Pipeline

| Step | Module (`backend/app/rag/`) | What it does |
|---|---|---|
| Load | `loader.py` | Extracts text per page with pypdf and notes which lines are headings; reads document code, title and version |
| Read visuals | `image_text.py` | Gemini reads every embedded picture (notices, tables, charts, diagrams, photos, logos), diagrams and charts drawn into a page, and scanned pages |
| Chunk | `chunker.py` | Splits by heading (handbook pages by footer and sub-heading), keeping bullets and table rows whole, at most 120 words |
| Embed | `embeddings.py` | `sentence-transformers/all-MiniLM-L6-v2`, run locally (downloaded on first use) |
| Store | `vector_store.py` | Weaviate collection `PolicyChunk`, cosine distance, vectors supplied by the backend |
| Retrieve | `retriever.py` | Hybrid search: meaning and BM25 keyword match weighted equally; 4 passages, plus what was read from pictures on their pages |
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

`POST /knowledge/query` returns the answer and the passages it cites. The user is referred to staff when retrieval finds nothing (Gemini is not called), when Gemini reports that the passages do not answer the question, or when its answer cites none of them. A failed Gemini call returns 503.

Gemini receives the question and the retrieved passages, never student records. Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. An environment variable of the same name overrides `.env`, so remove any old one.

Checked by hand with `gemini-3.1-flash-lite`: 45 questions, including values found only in posters, notices, a map and charts, were answered correctly or referred to staff as expected, and an instruction planted in a question was not followed. Of two further sets of 16 questions, 16 and 14 were handled correctly.

## Search and cut-off

Meaning search finds differently worded text; BM25 finds exact words, names and codes. Weaviate combines them (`retrieval_alpha`, 0.5), and a passage's `score` is that combined value. BM25 is given the question without filler words such as "can" and "my".

Passages are returned only if meaning search finds one with similarity of at least 0.28 (`retrieval_min_score`), or one passage holds every word of the question.

Measured with `tests/integration/test_knowledge.py`:

| Weight of meaning search | Policy in the top 4 (41 questions) | Ranks of the passages meaning search alone had missed |
|---|---|---|
| 1.0 (meaning only) | 41 | 3rd, 3rd, not found |
| 0.5 | 41 | 1st, 1st, 2nd |

The cut-off rejects questions that are off the subject. It no longer rejects campus questions that no document answers, such as the staff parking fee: those reach Gemini, which refers the user to staff. Before keyword search the cut-off was 0.38 and refused more of them by itself, at the price of missing facts the documents hold. Adding documents or changing the model means measuring again.

## Known limits

- Photo and logo descriptions are returned only when the question mentions a photo, picture, image or logo.
- Readings are Gemini's and can be wrong.
- A document without headings is split page by page, so its citations name pages, not sections.
- Questions worded unlike the document can still be referred to staff. Seen with "Which form do I use to request installments?" (the list of forms is not among the passages retrieved) and "What is the speed limit on campus?" (the handbook says "Keep to 15 km/h").
- Automated tests use a stand-in for Gemini, so they do not measure the wording of real answers.

## Differences between the documents and the approved design

Settled for attendance correction; policy answers still quote the documents.

| Topic | Policy documents | Approved design |
|---|---|---|
| Attendance correction approver | The instructor, otherwise the program coordinator | Assigned teacher or department HOD (there is no program coordinator role) |
| Attendance correction deadline | Within five working days of identifying the error, unless the course publishes a different period | Within five working days of the date the attendance was marked |
