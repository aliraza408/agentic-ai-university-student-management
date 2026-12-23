"""Answers are shown only when they rest on supplied passages."""

import pytest

from app.core.exceptions import ServiceUnavailable
from app.rag import answerer
from app.rag.chunker import Chunk
from app.rag.retriever import Passage

PASSAGES = [Passage(Chunk("NUT-X-00%d" % n, "Policy %d" % n, "1.0", "p.pdf", "Rules", 1, n, "Text %d" % n), 0.9)
            for n in (1, 2)]


class FakeModel:
    def __init__(self, reply):
        self.reply, self.messages = reply, None

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        self.messages = messages
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def model(monkeypatch):
    def use(reply):
        fake = FakeModel(reply)
        monkeypatch.setattr(answerer, "get_llm", lambda: fake)
        return fake

    return use


def draft(**values):
    return answerer.Draft(**{"answered": True, "answer": "Yes.", "sources": [2], **values})


def test_only_the_cited_passages_are_returned(model):
    fake = model(draft(sources=[2, 2, 7]))
    result = answerer.answer("Question?", PASSAGES)
    assert result.text == "Yes." and result.passages == [PASSAGES[1]]
    assert "[2] Policy 2, Rules" in fake.messages[1][1]


@pytest.mark.parametrize("values", [{"sources": []}, {"sources": [9]}, {"answered": False}, {"answer": " "}])
def test_unsupported_answers_are_withheld(model, values):
    model(draft(**values))
    assert answerer.answer("Question?", PASSAGES) is None


def test_without_passages_the_model_is_not_called(model):
    fake = model(draft())
    assert answerer.answer("Question?", []) is None and fake.messages is None


def test_a_failed_model_call_is_reported_as_unavailable(model):
    model(TimeoutError())
    with pytest.raises(ServiceUnavailable):
        answerer.answer("Question?", PASSAGES)
