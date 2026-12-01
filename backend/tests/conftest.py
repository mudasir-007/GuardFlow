"""Shared fakes so every test runs offline (no API keys, no network)."""

import sys
from pathlib import Path
from typing import Any, Optional

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import knowledge_base  # noqa: E402
from cache import ResponseCache  # noqa: E402
from main import create_app  # noqa: E402


class ScriptedLLM(BaseChatModel):
    """Fake chat model that answers according to which prompt it receives.

    grade_mode: "always"        -> every doc scores 1.0
                "never"         -> every doc scores 0.0
                "after_rewrite" -> 0.0 until the rewriter has run, then 1.0
    """

    grade_mode: str = "always"
    answer: str = "LangGraph builds stateful agents. (source: langgraph_docs.md)"
    calls: list = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _generate(self, messages, stop: Optional[list] = None, run_manager: Any = None, **kw):
        text = " ".join(str(m.content) for m in messages).lower()
        if "relevance grader" in text:
            self.calls.append("grade")
            if self.grade_mode == "always":
                reply = "1.0"
            elif self.grade_mode == "never":
                reply = "0.0"
            else:
                reply = "1.0" if "rewrite" in self.calls else "0.0"
        elif "query rewriter" in text:
            self.calls.append("rewrite")
            reply = "LangGraph stateful graph agents"
        else:
            self.calls.append("generate")
            reply = self.answer
        msg = AIMessage(
            content=reply,
            usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        )
        return ChatResult(generations=[ChatGeneration(message=msg)])


class FakeAgent:
    """Stands in for ProductionAgent in API tests."""

    def __init__(self, answer="Paris is the capital of France.", raises=None):
        self.answer = answer
        self.raises = raises
        self.queries: list[str] = []

    def invoke(self, query, callbacks=None):
        self.queries.append(query)
        if self.raises:
            raise self.raises
        return {"answer": self.answer, "sources": ["fake.md"], "retries": 0, "relevance_score": 1.0}


@pytest.fixture
def vectorstore():
    return knowledge_base.build_vectorstore(DeterministicFakeEmbedding(size=32))


@pytest.fixture
def make_client():
    def _make(agent=None, cache=None):
        app = create_app(agent=agent, cache=cache or ResponseCache())
        return TestClient(app)  # used as context manager by callers for lifespan

    return _make
