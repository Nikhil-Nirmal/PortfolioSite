"""FastAPI app exposing the portfolio RAG assistant."""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import BACKEND_DIR, get_settings
from .rag import QuotaExceeded, RagPipeline

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)-8s %(name)s: %(message)s"
)
log = logging.getLogger("portfolio-rag")

settings = get_settings()
pipeline = RagPipeline(settings)

# Per-IP sliding window, in memory. On a single server that's exact; on serverless
# (Vercel) each warm instance keeps its own window, so it's a speed bump rather than a
# hard limit. The provider's own quota is the real backstop either way.
_hits: dict[str, deque[float]] = defaultdict(deque)


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info("Building index...")
    pipeline.ensure_built()
    log.info(
        "Ready: %d chunks, mode=%s",
        len(pipeline.chunks),
        "generated" if settings.has_api_key else "retrieval-only",
    )
    yield


app = FastAPI(
    title="Nikhil Nirmal - Portfolio RAG Assistant",
    description="Answers questions about Nikhil's background, grounded in his resume "
    "and project notes.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2)


class ChatResponse(BaseModel):
    answer: str
    sources: list[str]
    grounded: bool
    mode: str
    elapsed_ms: int


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(ip: str) -> None:
    now = time.monotonic()
    window = settings.rate_limit_window_seconds
    bucket = _hits[ip]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_requests:
        raise HTTPException(
            status_code=429,
            detail="Too many questions in a short time. Please wait a minute.",
        )
    bucket.append(now)


@app.get("/api/health")
def health() -> dict:
    pipeline.ensure_built()
    return {
        "status": "ok",
        "chunks": len(pipeline.chunks),
        "mode": "generated" if settings.has_api_key else "retrieval-only",
        "chat_model": settings.chat_model if settings.has_api_key else None,
    }


@app.get("/api/suggestions")
def suggestions() -> dict:
    return {
        "suggestions": [
            "What AI projects has Nikhil built?",
            "Does he have experience with RAG?",
            "What is his strongest project?",
            "What's his education and experience?",
            "How do I contact him?",
        ]
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    _check_rate_limit(_client_ip(request))

    question = payload.question.strip()
    if len(question) > settings.max_question_chars:
        raise HTTPException(
            status_code=413,
            detail=f"Question is too long (max {settings.max_question_chars} characters).",
        )

    started = time.perf_counter()
    try:
        pipeline.ensure_built()
        result = pipeline.answer(question)
    except QuotaExceeded:
        log.warning("Provider quota exhausted")
        raise HTTPException(
            status_code=429,
            detail=(
                "The assistant has hit its daily free-tier limit. Try the "
                "'projects' command meanwhile, or email nikhilnirmal783@gmail.com."
            ),
        ) from None
    except Exception:  # noqa: BLE001
        log.exception("Failed to answer question")
        raise HTTPException(
            status_code=503,
            detail="The assistant is unavailable right now. Please try again shortly.",
        ) from None

    return ChatResponse(
        answer=result.answer,
        sources=result.sources,
        grounded=result.grounded,
        mode=result.mode,
        elapsed_ms=int((time.perf_counter() - started) * 1000),
    )


# Serve the portfolio itself during local development, so the whole thing runs from
# http://localhost:8000. In production the static site is hosted separately.
_SITE_DIR = BACKEND_DIR.parent
if (_SITE_DIR / "index.html").exists():
    app.mount("/", StaticFiles(directory=_SITE_DIR, html=True), name="site")
