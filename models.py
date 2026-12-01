"""
models.py - Pydantic schemas for request / response payloads.

Every payload that crosses the API boundary is defined here, so FastAPI
validates input automatically and generates accurate OpenAPI docs at /docs.
"""

import os
from typing import Optional

from pydantic import BaseModel, Field, field_validator

# Hard cap on a single user message. Also enforced again in security.py.
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "2000"))


class ChatRequest(BaseModel):
    """Body of POST /chat."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=MAX_INPUT_CHARS,
        description="The user's question.",
        examples=["What is LangGraph?"],
    )
    user_id: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Optional caller id; only used for logging / trace metadata.",
    )

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("message must not be blank")
        return v


class PipelineStep(BaseModel):
    """One stage of the request pipeline, shown as a trace in the UI."""

    name: str = Field(..., description="e.g. 'security', 'cache', 'agent:grade'.")
    status: str = Field(..., description="passed / hit / miss / done / cleaned ...")
    duration_ms: float = 0.0
    detail: str = ""


class ChatResponse(BaseModel):
    """Body returned by POST /chat on success."""

    response: str = Field(..., description="The agent's final, validated answer.")
    cached: bool = Field(..., description="True if served from the response cache.")
    sources: list[str] = Field(
        default_factory=list, description="Knowledge-base documents used."
    )
    security_notes: list[str] = Field(
        default_factory=list,
        description="What the security layer did (e.g. 'Input PII masked: email').",
    )
    pipeline: list[PipelineStep] = Field(
        default_factory=list, description="Per-stage trace of how the answer was produced."
    )
    retries: int = Field(0, description="Query rewrites the agent needed.")
    relevance_score: Optional[float] = None
    request_id: str
    latency_ms: float


class HealthResponse(BaseModel):
    """Body returned by GET /health."""

    status: str = Field(..., description="'ok' or 'degraded' (agent not ready).")
    version: str
    uptime_seconds: float
    agent_ready: bool
    cache_size: int
    tracing_enabled: bool
    mode: str = Field("llm", description="'llm' (real model) or 'demo' (offline keyword agent).")
    auth_required: bool = False
    max_input_chars: int = MAX_INPUT_CHARS
    cache_ttl_seconds: int = 0


class MetricsResponse(BaseModel):
    """Body returned by GET /metrics (aggregated in-process metrics)."""

    total_requests: int
    total_errors: int
    blocked_requests: int
    error_rate: float
    avg_latency_ms: float
    total_input_tokens: int
    total_output_tokens: int
    cache_hit_rate: float
    cache_size: int


class ErrorResponse(BaseModel):
    """Uniform error body (400 blocked input, 500 internal, 503 not ready)."""

    error: str
    detail: str
    request_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Security playground
# ---------------------------------------------------------------------------
class SecurityCheckRequest(BaseModel):
    """Body of POST /security/check - dry-run the security layer on any text."""

    text: str = Field(..., min_length=1, max_length=20000)
    kind: str = Field("input", pattern="^(input|output)$",
                      description="'input' runs the input checks, 'output' the output validator.")


class SecurityCheckResponse(BaseModel):
    is_safe: bool
    reason: Optional[str] = None
    sanitized_text: str = ""
    pii_found: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------
class CacheStats(BaseModel):
    size: int
    hits: int
    misses: int
    hit_rate: float
    ttl_seconds: int
    max_size: int


class CacheClearResponse(BaseModel):
    cleared: int


# ---------------------------------------------------------------------------
# Knowledge base
# ---------------------------------------------------------------------------
class DocumentIn(BaseModel):
    """Body of POST /knowledge/documents."""

    source: str = Field(..., min_length=1, max_length=100, pattern=r"^[\w .\-]+$",
                        description="Name shown as the citation, e.g. 'notes.md'.")
    text: str = Field(..., min_length=20, max_length=20000)


class SourceInfo(BaseModel):
    source: str
    chunks: int


class KnowledgeResponse(BaseModel):
    total_chunks: int
    sources: list[SourceInfo]


class DocumentAdded(BaseModel):
    source: str
    chunks_added: int
    pii_masked: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Request log
# ---------------------------------------------------------------------------
class RequestLogEntry(BaseModel):
    """One recent /chat request (queries are stored already PII-masked)."""

    request_id: str
    timestamp: str
    status: str = Field(..., description="ok / cached / blocked / error")
    http_status: int
    latency_ms: float
    query_preview: str = ""
    cached: bool = False
    reason: Optional[str] = None
