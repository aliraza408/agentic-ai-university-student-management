"""Index the policy documents.  Run from backend/:  python -m scripts.ingest_documents"""

from app.rag.ingestion import ingest


def main() -> None:
    counts = ingest()
    for name, count in counts.items():
        print(f"{count:4}  {name}")
    print(f"{sum(counts.values()):4}  passages from {len(counts)} documents")


if __name__ == "__main__":
    main()
