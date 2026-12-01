"""
monitoring.py - observability: structured logs, metrics, LangSmith tracing.

Three pillars of visibility:
  1. Logs    -> JSON lines (easy for log aggregators such as Render, Datadog)
  2. Metrics -> latency, token usage, error rate, cache hit rate  (/metrics)
  3. Traces  -> LangSmith, enabled purely through environment variables
"""

import json
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler


# ---------------------------------------------------------------------------
# 1. Structured JSON logging
# ---------------------------------------------------------------------------
class JSONFormatter(logging.Formatter):
    """Format every log record as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
        }
        if hasattr(record, "extra_data"):
            log_obj.update(record.extra_data)
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj, default=str)


def setup_logging(name: str = "production_api") -> logging.Logger:
    """Create (once) a logger that writes JSON to stdout."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)
        logger.propagate = False
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    return logger


def log_event(logger: logging.Logger, level: int, message: str, **data: Any) -> None:
    """Log `message` with extra key/values merged into the JSON line."""
    logger.log(level, message, extra={"extra_data": data})


# ---------------------------------------------------------------------------
# 2. Metrics
# ---------------------------------------------------------------------------
class MetricsCollector:
    """Thread-safe in-process metrics aggregation."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_total = 0
        self.errors_total = 0
        self.blocked_total = 0
        self.latency_sum_ms = 0.0
        self.tokens_input = 0
        self.tokens_output = 0
        self.cache_hits = 0
        self.cache_misses = 0

    def record_request(
        self,
        latency_ms: float,
        input_tokens: int = 0,
        output_tokens: int = 0,
        error: bool = False,
        cache_hit: bool = False,
    ) -> None:
        with self._lock:
            self.requests_total += 1
            self.latency_sum_ms += latency_ms
            self.tokens_input += input_tokens
            self.tokens_output += output_tokens
            if error:
                self.errors_total += 1
            if cache_hit:
                self.cache_hits += 1
            else:
                self.cache_misses += 1

    def record_blocked(self) -> None:
        """A request rejected by the security layer (counted as a request)."""
        with self._lock:
            self.requests_total += 1
            self.blocked_total += 1

    def get_summary(self) -> dict:
        with self._lock:
            cache_total = self.cache_hits + self.cache_misses
            timed = self.requests_total - self.blocked_total
            return {
                "total_requests": self.requests_total,
                "total_errors": self.errors_total,
                "blocked_requests": self.blocked_total,
                "error_rate": (self.errors_total / self.requests_total)
                if self.requests_total
                else 0.0,
                "avg_latency_ms": round(self.latency_sum_ms / timed, 2) if timed else 0.0,
                "total_input_tokens": self.tokens_input,
                "total_output_tokens": self.tokens_output,
                "cache_hit_rate": (self.cache_hits / cache_total) if cache_total else 0.0,
            }


def estimate_tokens(text: str) -> int:
    """Rough fallback token estimate (~4/3 tokens per word)."""
    return len(text.split()) * 4 // 3


class TokenUsageCallback(BaseCallbackHandler):
    """Sum real token usage over every LLM call made while handling a request."""

    def __init__(self) -> None:
        self.input_tokens = 0
        self.output_tokens = 0

    def on_llm_end(self, response, **kwargs) -> None:  # noqa: D401
        for generations in response.generations:
            for gen in generations:
                usage = getattr(getattr(gen, "message", None), "usage_metadata", None)
                if usage:
                    self.input_tokens += usage.get("input_tokens", 0)
                    self.output_tokens += usage.get("output_tokens", 0)


# ---------------------------------------------------------------------------
# 3. LangSmith tracing
# ---------------------------------------------------------------------------
def configure_langsmith() -> bool:
    """Make LANGCHAIN_* and LANGSMITH_* variables interchangeable.

    The video uses LANGCHAIN_API_KEY / LANGCHAIN_PROJECT; newer SDKs read
    LANGSMITH_*. Set either family and both are populated. Tracing turns on
    automatically when an API key exists, unless tracing is set explicitly.
    Returns True if tracing is enabled.
    """
    def mirror(a: str, b: str) -> None:
        if os.getenv(a) and not os.getenv(b):
            os.environ[b] = os.environ[a]
        elif os.getenv(b) and not os.getenv(a):
            os.environ[a] = os.environ[b]

    mirror("LANGCHAIN_API_KEY", "LANGSMITH_API_KEY")
    mirror("LANGCHAIN_PROJECT", "LANGSMITH_PROJECT")
    mirror("LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING")

    has_key = bool(os.getenv("LANGSMITH_API_KEY"))
    explicit = os.getenv("LANGSMITH_TRACING")
    if explicit is None and has_key:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGCHAIN_TRACING_V2"] = "true"

    os.environ.setdefault("LANGSMITH_PROJECT", "production-llm-api")
    os.environ.setdefault("LANGCHAIN_PROJECT", os.environ["LANGSMITH_PROJECT"])

    return has_key and os.getenv("LANGSMITH_TRACING", "").lower() == "true"
