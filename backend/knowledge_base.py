"""
knowledge_base.py - the documents the agent retrieves from.

Ships with a small built-in knowledge base so the API works out of the box.
Point KNOWLEDGE_DIR at a folder of .md / .txt files to add your own.
The vector store is in-memory (rebuilt at startup): no extra database to host.
"""

import os
from pathlib import Path
from typing import Optional

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore

SAMPLE_DOCUMENTS = [
    Document(
        page_content=(
            "LangChain is a framework for developing applications powered by language "
            "models. It was created by Harrison Chase in October 2022. Core components "
            "are models, prompts, chains, agents and memory."
        ),
        metadata={"source": "langchain_overview.md"},
    ),
    Document(
        page_content=(
            "LangGraph is a library for building stateful, multi-actor applications "
            "with LLMs. It models a workflow as a graph: nodes are functions that read "
            "and update a shared state, edges define transitions, and conditional edges "
            "branch on the state. Cycles let an agent loop, for example to retry "
            "retrieval. Key features: state management, persistence, streaming and "
            "human-in-the-loop."
        ),
        metadata={"source": "langgraph_docs.md"},
    ),
    Document(
        page_content=(
            "LangSmith is the observability platform for LLM applications. It records "
            "a trace of every run: prompts, model outputs, tool calls, latency, token "
            "usage and errors. Enable it with environment variables: set the LangSmith "
            "(or LANGCHAIN) API key, the project name, and turn tracing on. Functions "
            "decorated with @traceable show up as named runs in the dashboard. "
            "LangSmith has a free tier."
        ),
        metadata={"source": "langsmith_observability.md"},
    ),
    Document(
        page_content=(
            "Retrieval-augmented generation (RAG) answers questions using your own "
            "documents. Documents are split into chunks, embedded as vectors and stored "
            "in a vector store. At query time the most similar chunks are retrieved and "
            "passed to the LLM as context. Agentic RAG adds a grading step: if the "
            "retrieved chunks are not relevant, the query is rewritten and retrieval is "
            "retried before answering."
        ),
        metadata={"source": "rag_basics.md"},
    ),
    Document(
        page_content=(
            "A production LLM API needs a security layer. Input sanitization blocks "
            "prompt-injection phrases such as 'ignore previous instructions'. A PII "
            "detector masks emails, phone numbers, SSNs and credit-card numbers before "
            "text reaches the model. Output validation checks the answer for leaked PII "
            "or secrets before it is returned to the user."
        ),
        metadata={"source": "security_layer.md"},
    ),
    Document(
        page_content=(
            "Response caching cuts cost and latency. Normalise each query (lower-case, "
            "trim whitespace), hash it to build a cache key, and store the answer with a "
            "time-to-live (TTL). Repeated questions are served from memory without an "
            "LLM call, which commonly saves 30-60 percent of LLM spend on repetitive "
            "traffic."
        ),
        metadata={"source": "caching.md"},
    ),
    Document(
        page_content=(
            "FastAPI is a Python web framework for building APIs. Request and response "
            "bodies are Pydantic models, which gives automatic validation and "
            "interactive docs at /docs. A /health endpoint lets a hosting platform "
            "check that the service is alive. Run it with uvicorn."
        ),
        metadata={"source": "fastapi.md"},
    ),
    Document(
        page_content=(
            "Render can host the API as a web service. A render.yaml file describes the "
            "service as infrastructure-as-code: the build command (pip install -r "
            "requirements.txt), the start command (uvicorn main:app --host 0.0.0.0 "
            "--port $PORT), the health-check path and the environment variables. With "
            "auto-deploy, every push to the connected GitHub branch redeploys the "
            "service. Secret values are entered in the dashboard, never committed."
        ),
        metadata={"source": "deployment_render.md"},
    ),
]


def chunk_text(text: str, max_chars: int = 800) -> list[str]:
    """Split on blank lines, packing paragraphs up to roughly max_chars."""
    chunks, current = [], ""
    for para in (p.strip() for p in text.split("\n\n")):
        if not para:
            continue
        if current and len(current) + len(para) > max_chars:
            chunks.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}".strip()
    if current:
        chunks.append(current)
    return chunks


def load_documents(extra_dir: Optional[str] = None) -> list[Document]:
    """Built-in documents plus any .md/.txt files found in extra_dir."""
    docs = list(SAMPLE_DOCUMENTS)
    extra_dir = extra_dir or os.getenv("KNOWLEDGE_DIR")
    if extra_dir and Path(extra_dir).is_dir():
        for path in sorted(Path(extra_dir).rglob("*")):
            if path.suffix.lower() in {".md", ".txt"}:
                text = path.read_text(encoding="utf-8", errors="ignore")
                for chunk in chunk_text(text):
                    docs.append(Document(page_content=chunk, metadata={"source": path.name}))
    return docs


def build_vectorstore(embeddings, documents: Optional[list[Document]] = None):
    """Embed the documents into an in-memory vector store."""
    return InMemoryVectorStore.from_documents(documents or load_documents(), embeddings)
