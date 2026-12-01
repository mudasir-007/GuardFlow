"""
demo_agent.py - offline stand-in for ProductionAgent (DEMO_MODE=true).

No API key, no LLM, no embeddings: retrieval is plain keyword overlap and the
"answer" is stitched from the best-matching chunks. It exists so you can run
the whole stack (security, cache, metrics, React/Streamlit UI) before you have
a key. It exposes the same interface as ProductionAgent.
"""

import re
import time
from collections import Counter
from typing import Optional

from langchain_core.documents import Document

import knowledge_base

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "of", "to", "in", "on", "for", "and", "or",
    "what", "how", "why", "do", "does", "it", "its", "with", "that", "this", "can",
    "i", "you", "me", "my", "be", "by", "as", "at", "from", "about", "tell", "explain",
}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS and len(t) > 1}


class DemoAgent:
    mode = "demo"

    def __init__(self, documents: Optional[list[Document]] = None, k: int = 2) -> None:
        self.documents = list(documents or knowledge_base.load_documents())
        self.k = k

    def list_sources(self) -> dict[str, int]:
        counts = Counter(d.metadata.get("source", "unknown") for d in self.documents)
        return dict(sorted(counts.items()))

    def add_document(self, source: str, text: str) -> int:
        chunks = knowledge_base.chunk_text(text)
        self.documents += [Document(page_content=c, metadata={"source": source}) for c in chunks]
        return len(chunks)

    def invoke(self, query: str, callbacks: Optional[list] = None) -> dict:
        trace: list[dict] = []
        t0 = time.perf_counter()
        q = _tokens(query)

        scored = []
        for doc in self.documents:
            overlap = len(q & _tokens(doc.page_content))
            if overlap:
                scored.append((overlap / max(len(q), 1), doc))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[: self.k]
        t1 = time.perf_counter()
        trace.append({"node": "retrieve", "duration_ms": round((t1 - t0) * 1000, 2),
                      "detail": f"{len(top)} chunks by keyword overlap"})

        if not top:
            trace.append({"node": "fallback", "duration_ms": 0.0,
                          "detail": "no matching documents - returned fallback message"})
            return {"answer": "[demo mode] I couldn't find anything relevant in the knowledge base.",
                    "sources": [], "retries": 0, "relevance_score": 0.0, "trace": trace}

        parts = [f"{d.page_content.strip()} (source: {d.metadata.get('source', '?')})" for _, d in top]
        trace.append({"node": "generate", "duration_ms": 0.0,
                      "detail": "stitched answer from top chunks (no LLM in demo mode)"})
        return {
            "answer": "[demo mode - no LLM] " + " ".join(parts),
            "sources": sorted({d.metadata.get("source", "unknown") for _, d in top}),
            "retries": 0,
            "relevance_score": round(top[0][0], 2),
            "trace": trace,
        }
