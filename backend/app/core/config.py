"""Settings read from environment variables, or the project's .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Inside a container the file is absent and environment variables are used.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    app_env: str = "development"
    seed_user_password: str | None = None
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    weaviate_host: str = "localhost"
    weaviate_http_port: int = 8081
    weaviate_grpc_port: int = 50052
    weaviate_api_key: str = ""
    weaviate_collection: str = "PolicyChunk"
    policy_documents_dir: str = str(Path(__file__).resolve().parents[3] / "policy_documents")
    # What Gemini read from the pictures in those documents, so each is read only once.
    picture_readings_file: str = str(Path(__file__).resolve().parents[2] / "data" / "image_text.json")
    # Passages scoring below this cosine similarity are not returned. See docs/knowledge_base.md.
    # Meaning-search similarity the best passage needs before Gemini is asked.
    attendance_minimum_percent: int = 75  # Attendance Policy, NUT-ACA-ATT-001
    attendance_correction_working_days: int = 5  # Attendance Policy, NUT-ACA-ATT-001
    max_installments: int = 3
    retrieval_min_score: float = 0.28
    # Weight of meaning search against BM25 keyword search: 1 is meaning only.
    retrieval_alpha: float = 0.5
    retrieval_limit: int = 4
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_timeout_seconds: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
