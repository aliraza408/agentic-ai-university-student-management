"""The Gemini chat model, shared by everything that calls the LLM."""

from functools import lru_cache

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable


@lru_cache
def get_llm():
    settings = get_settings()
    if not settings.gemini_api_key:
        raise ServiceUnavailable("The language model is not configured")
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=settings.gemini_model, api_key=settings.gemini_api_key,
                                  timeout=settings.gemini_timeout_seconds, max_retries=2)
