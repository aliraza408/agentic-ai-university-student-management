"""Who may use the knowledge endpoints, and what happens without Weaviate."""

import pytest

from app.core.config import get_settings


@pytest.mark.parametrize("path", ["/knowledge/search", "/knowledge/query"])
def test_knowledge_requires_sign_in(api, path):
    assert api.client.post(path, json={"question": "attendance"}).status_code == 401


@pytest.mark.parametrize("account", ["student01", "teacher1", "hod.cs", "finance"])
def test_only_admins_rebuild_the_index(api, account):
    assert api.client.post("/knowledge/ingest", headers=api.login(account)).status_code == 403


def test_search_reports_an_unreachable_vector_store(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "weaviate_http_port", 1)
    monkeypatch.setattr(get_settings(), "weaviate_grpc_port", 2)
    response = api.client.post("/knowledge/search", headers=api.login("student01"),
                               json={"question": "attendance"})
    assert response.status_code == 503
