"""
main.py - FastAPI entry point. Wires the independent modules into one pipeline.

POST /chat pipeline (strict order):
    1. Security   security.validate(input)   -> block injections, mask PII
    2. Cache      cache.get(query)           -> hit? return immediately
    3. Agent      agent.invoke(query)        -> LangGraph self-correcting RAG
    4. Output     security.validate_output() -> mask PII / block secrets
    5. Store      cache.save(query, result)  -> serve future repeats for free

Endpoints
    GET    /                       service info
    GET    /health                 liveness + mode + limits (used by Render and the UIs)
    POST   /chat                   the pipeline above
    POST   /security/check         dry-run the security layer on any text
    GET    /metrics                aggregated latency / tokens / errors / cache rate
    GET    /requests               recent /chat requests (PII-masked)
    GET    /cache                  cache statistics
    DELETE /cache                  clear the cache
    GET    /knowledge              indexed sources and chunk counts
    POST   /knowledge/documents    add a document to the knowledge base

Run locally:  uvicorn main:app --reload          (docs at http://localhost:8000/docs)
Set API_KEY to require an `X-API-Key` header everywhere except / and /health.
Set DEMO_MODE=true to run without any LLM key.
"""

import hmac
import logging
import os
import time
import uuid
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()  # must run before the modules below read the environment

from cache import ResponseCache  # noqa: E402
from models import (  # noqa: E402
    CacheClearResponse,
    CacheStats,
    ChatRequest,
    ChatResponse,
    DocumentAdded,
    DocumentIn,
    ErrorResponse,
    HealthResponse,
    KnowledgeResponse,
    MetricsResponse,
    PipelineStep,
    RequestLogEntry,
    SecurityCheckRequest,
    SecurityCheckResponse,
    SourceInfo,
)
from monitoring import (  # noqa: E402
    MetricsCollector,
    TokenUsageCallback,
    configure_langsmith,
    estimate_tokens,
    log_event,
    setup_logging,
)
from security import SecurityLayer  # noqa: E402

VERSION = "2.0.0"
logger = setup_logging()


def _truthy(value: Optional[str]) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def create_app(
    agent=None,
    cache: Optional[ResponseCache] = None,
    api_key: Optional[str] = None,
    demo_mode: Optional[bool] = None,
) -> FastAPI:
    """App factory. Tests pass fakes; production uses the defaults (env-driven)."""
    api_key = api_key if api_key is not None else (os.getenv("API_KEY") or None)
    demo = demo_mode if demo_mode is not None else _truthy(os.getenv("DEMO_MODE"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.tracing = configure_langsmith()
        if agent is not None:
            app.state.agent = agent
        elif demo:
            from demo_agent import DemoAgent

            app.state.agent = DemoAgent()
            log_event(logger, logging.INFO, "demo agent ready (no LLM)")
        else:
            try:
                from agent import ProductionAgent

                app.state.agent = ProductionAgent()
                log_event(logger, logging.INFO, "agent ready")
            except Exception as exc:  # missing key, bad model name, ...
                app.state.agent = None
                log_event(logger, logging.ERROR, "agent failed to start", error=str(exc))
        log_event(logger, logging.INFO, "startup complete", tracing=app.state.tracing)
        yield

    app = FastAPI(
        title="Production LLM API",
        description="Security layer + response cache + LangGraph agent + observability.",
        version=VERSION,
        lifespan=lifespan,
    )

    app.state.started = time.time()
    app.state.agent = agent
    app.state.tracing = False
    app.state.cache = cache or ResponseCache()
    app.state.metrics = MetricsCollector()
    app.state.security = SecurityLayer()
    app.state.recent = deque(maxlen=100)

    origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
    if origins:  # no CORS headers at all unless explicitly configured
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST", "DELETE"],
            allow_headers=["*"],
        )

    # ----------------------------------------------------------------- auth
    def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
        if api_key and not (x_api_key and hmac.compare_digest(x_api_key, api_key)):
            raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header.")

    protected = [Depends(require_api_key)]

    # -------------------------------------------------------------- helpers
    def error(status: int, err: str, detail: str, request_id: Optional[str] = None):
        body = ErrorResponse(error=err, detail=detail, request_id=request_id)
        return JSONResponse(status_code=status, content=body.model_dump())

    def log_request(request_id, status, http_status, latency, preview="", cached=False, reason=None):
        app.state.recent.appendleft(
            RequestLogEntry(
                request_id=request_id,
                timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                status=status,
                http_status=http_status,
                latency_ms=round(latency, 2),
                query_preview=preview[:120],
                cached=cached,
                reason=reason,
            )
        )

    # ------------------------------------------------------------------ chat
    @app.post(
        "/chat",
        response_model=ChatResponse,
        dependencies=protected,
        responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse},
                   503: {"model": ErrorResponse}},
    )
    def chat(req: ChatRequest):
        # Plain `def` -> FastAPI runs it in a worker thread, so the blocking
        # LLM call never stalls the event loop.
        start = time.perf_counter()
        request_id = uuid.uuid4().hex[:12]
        st = app.state

        def elapsed_ms() -> float:
            return (time.perf_counter() - start) * 1000

        # 1. Security check ------------------------------------------------
        sec = st.security.validate(req.message)
        sec_ms = round(elapsed_ms(), 2)
        if not sec.is_safe:
            latency = elapsed_ms()
            st.metrics.record_blocked()
            log_event(logger, logging.WARNING, "request blocked",
                      request_id=request_id, reason=sec.reason, pattern=sec.detail)
            # Raw text of a blocked request is never stored.
            log_request(request_id, "blocked", 400, latency, "[blocked]", reason=sec.reason)
            return error(400, "request_blocked", sec.reason or "Blocked", request_id)

        query = sec.sanitized_text  # PII already masked
        pipeline = [PipelineStep(
            name="security", status="passed", duration_ms=sec_ms,
            detail="; ".join(sec.notes) or "no injection or PII found")]

        # 2. Cache lookup --------------------------------------------------
        t = time.perf_counter()
        cached = st.cache.get(query)
        cache_ms = round((time.perf_counter() - t) * 1000, 2)
        if cached is not None:
            latency = elapsed_ms()
            st.metrics.record_request(latency, cache_hit=True)
            log_event(logger, logging.INFO, "cache hit",
                      request_id=request_id, latency_ms=round(latency, 2))
            log_request(request_id, "cached", 200, latency, query, cached=True)
            pipeline.append(PipelineStep(name="cache", status="hit", duration_ms=cache_ms,
                                         detail="served from memory - no LLM call"))
            return ChatResponse(
                response=cached["response"],
                cached=True,
                sources=cached["sources"],
                security_notes=sec.notes,
                pipeline=pipeline,
                retries=cached.get("retries", 0),
                relevance_score=cached.get("relevance_score"),
                request_id=request_id,
                latency_ms=round(latency, 2),
            )
        pipeline.append(PipelineStep(name="cache", status="miss", duration_ms=cache_ms,
                                     detail="not cached - calling the agent"))

        # 3. Agent invocation ---------------------------------------------
        if st.agent is None:
            log_request(request_id, "error", 503, elapsed_ms(), query, reason="agent unavailable")
            return error(503, "agent_unavailable",
                         "The agent is not ready. Check server logs / API keys "
                         "(or start with DEMO_MODE=true).", request_id)

        usage = TokenUsageCallback()
        try:
            result = st.agent.invoke(query, callbacks=[usage])
        except Exception as exc:
            latency = elapsed_ms()
            st.metrics.record_request(latency, error=True)
            log_event(logger, logging.ERROR, "agent error",
                      request_id=request_id, error=str(exc), user_id=req.user_id)
            log_request(request_id, "error", 500, latency, query, reason="internal error")
            # Never leak internals to the caller.
            return error(500, "internal_error", "Something went wrong.", request_id)

        for step in result.get("trace", []):
            pipeline.append(PipelineStep(
                name=f"agent:{step['node']}", status="done",
                duration_ms=step.get("duration_ms", 0.0), detail=step.get("detail", "")))

        # 4. Output validation --------------------------------------------
        t = time.perf_counter()
        ok, cleaned, reason = st.security.validate_output(result["answer"])
        notes = list(sec.notes)
        if not ok:
            notes.append(f"Output cleaned: {reason}")
        pipeline.append(PipelineStep(
            name="output_validation", status="passed" if ok else "cleaned",
            duration_ms=round((time.perf_counter() - t) * 1000, 2),
            detail=reason or "no PII or secrets in the answer"))

        # 5. Store in cache (never cache a fully blocked answer) -----------
        sources = result.get("sources", [])
        if cleaned != "[CONTENT BLOCKED]":
            st.cache.save(query, {"response": cleaned, "sources": sources,
                                  "retries": result.get("retries", 0),
                                  "relevance_score": result.get("relevance_score")})

        latency = elapsed_ms()
        in_tok = usage.input_tokens or estimate_tokens(query)
        out_tok = usage.output_tokens or estimate_tokens(cleaned)
        st.metrics.record_request(latency, in_tok, out_tok)
        log_event(logger, logging.INFO, "chat completed", request_id=request_id,
                  latency_ms=round(latency, 2), input_tokens=in_tok, output_tokens=out_tok,
                  retries=result.get("retries", 0), user_id=req.user_id)
        log_request(request_id, "ok", 200, latency, query)

        return ChatResponse(
            response=cleaned,
            cached=False,
            sources=sources,
            security_notes=notes,
            pipeline=pipeline,
            retries=result.get("retries", 0),
            relevance_score=result.get("relevance_score"),
            request_id=request_id,
            latency_ms=round(latency, 2),
        )

    # ------------------------------------------------------ security playground
    @app.post("/security/check", response_model=SecurityCheckResponse, dependencies=protected)
    def security_check(req: SecurityCheckRequest):
        """Dry-run the security layer. Nothing is cached, logged or counted."""
        layer = app.state.security
        if req.kind == "output":
            ok, cleaned, reason = layer.validate_output(req.text)
            return SecurityCheckResponse(
                is_safe=ok, reason=reason, sanitized_text=cleaned,
                pii_found=list(layer.pii_detector.detect(req.text)))
        res = layer.validate(req.text)
        return SecurityCheckResponse(
            is_safe=res.is_safe, reason=res.reason, sanitized_text=res.sanitized_text,
            pii_found=res.pii_found or list(layer.pii_detector.detect(req.text)),
            notes=res.notes)

    # ---------------------------------------------------------------- health
    @app.get("/health", response_model=HealthResponse)
    def health():
        """Liveness probe for Render. Always 200; 'degraded' if agent isn't ready."""
        st = app.state
        return HealthResponse(
            status="ok" if st.agent is not None else "degraded",
            version=VERSION,
            uptime_seconds=round(time.time() - st.started, 1),
            agent_ready=st.agent is not None,
            cache_size=len(st.cache),
            tracing_enabled=bool(st.tracing),
            mode=getattr(st.agent, "mode", "llm"),
            auth_required=bool(api_key),
            max_input_chars=st.security.max_input_chars,
            cache_ttl_seconds=st.cache.ttl_seconds,
        )

    # --------------------------------------------------------------- metrics
    @app.get("/metrics", response_model=MetricsResponse, dependencies=protected)
    def metrics():
        summary = app.state.metrics.get_summary()
        return MetricsResponse(**summary, cache_size=len(app.state.cache))

    @app.get("/requests", response_model=list[RequestLogEntry], dependencies=protected)
    def recent_requests(limit: int = Query(25, ge=1, le=100)):
        """Most recent /chat requests, newest first (queries are PII-masked)."""
        return list(app.state.recent)[:limit]

    # ----------------------------------------------------------------- cache
    @app.get("/cache", response_model=CacheStats, dependencies=protected)
    def cache_stats():
        return CacheStats(**app.state.cache.stats())

    @app.delete("/cache", response_model=CacheClearResponse, dependencies=protected)
    def cache_clear():
        n = len(app.state.cache)
        app.state.cache.clear()
        log_event(logger, logging.INFO, "cache cleared", entries=n)
        return CacheClearResponse(cleared=n)

    # ------------------------------------------------------------- knowledge
    @app.get("/knowledge", response_model=KnowledgeResponse, dependencies=protected)
    def knowledge():
        agent_ = app.state.agent
        if agent_ is None:
            return error(503, "agent_unavailable", "The agent is not ready.")
        counts = agent_.list_sources()
        return KnowledgeResponse(
            total_chunks=sum(counts.values()),
            sources=[SourceInfo(source=s, chunks=n) for s, n in counts.items()],
        )

    @app.post("/knowledge/documents", response_model=DocumentAdded, status_code=201,
              dependencies=protected)
    def add_document(doc: DocumentIn):
        """Index new text. PII is masked and injection phrases are rejected first."""
        st = app.state
        if st.agent is None:
            return error(503, "agent_unavailable", "The agent is not ready.")

        suspicious, reason = st.security.sanitizer.is_suspicious(doc.text)
        if suspicious:
            return error(400, "document_blocked", reason or "Blocked")

        text = st.security.sanitizer.sanitize(doc.text)
        pii = list(st.security.pii_detector.detect(text))
        if pii:
            text = st.security.pii_detector.mask(text)
        added = st.agent.add_document(doc.source, text)
        st.cache.clear()  # old answers may be stale now
        log_event(logger, logging.INFO, "document added", source=doc.source, chunks=added)
        return DocumentAdded(source=doc.source, chunks_added=added, pii_masked=pii)

    @app.get("/")
    def root():
        return {"service": "Production LLM API", "version": VERSION, "docs": "/docs"}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
