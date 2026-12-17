"""Configuration, loaded from environment variables or a .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = BACKEND_DIR / "knowledge"
CACHE_DIR = BACKEND_DIR / ".index_cache"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Provider -----------------------------------------------------------
    # Leave GOOGLE_API_KEY empty to run in offline mode: retrieval still works
    # and the API returns the retrieved passages instead of a generated answer.
    google_api_key: str = ""
    # Aliases rather than pinned versions: Google retires numbered Gemini models
    # fairly quickly, and a portfolio site nobody is maintaining should not 404 a
    # year from now. Pin a specific version here if you need reproducibility.
    #
    # *-lite, not the flagship flash: the free tier caps the flagship at 20 generate
    # requests PER DAY, which one curious visitor would exhaust. The lite models get
    # a much larger daily allowance and are more than capable of this extractive
    # task. Check limits at https://aistudio.google.com/docs/rate-limits
    chat_model: str = "gemini-flash-lite-latest"
    embedding_model: str = "models/gemini-embedding-001"
    temperature: float = 0.2
    max_output_tokens: int = 1024
    request_timeout_seconds: int = 45
    # Thinking tokens are billed against max_output_tokens, and this task is
    # extractive, so we ask for as little thinking as possible. Models disagree about
    # what they accept: the flagship flash takes 0, the lite models reject 0 but take
    # a small positive budget. None leaves the field off, which the lite models
    # accept; it's the default because a rejected value costs an extra round trip on
    # every serverless cold start. If you set a value the model rejects, the
    # pipeline drops it and retries automatically.
    thinking_budget: int | None = None
    # Sources shown to the visitor. Retrieval uses top_k; this only trims the list
    # under the answer, which gets noisy past three.
    max_sources_shown: int = 3

    # --- Retrieval ----------------------------------------------------------
    chunk_size: int = 700
    chunk_overlap: int = 120
    # 5 was too tight: the FAQ file answers most question-shaped queries, so it filled
    # the slots and pushed detailed project chunks out. 7 gets both.
    top_k: int = 7
    # Two gates, because they answer different questions.
    #
    # relevance_threshold: is this question about Nikhil at all? Applied to the top
    # hit only. Dense embeddings never score near zero -- with gemini-embedding-001,
    # "what is the capital of Brazil?" still scores 0.71 against this corpus, so a
    # naive low threshold lets anything through. Measured on this knowledge base:
    # off-topic questions peak at 0.727, genuine ones bottom out at 0.756.
    #
    # score_threshold: once the question IS in scope, which chunks are worth adding
    # to the context. Deliberately looser, so a relevant question still gets its
    # supporting detail.
    #
    # Both are specific to the embedding model. Re-measure if you change it:
    # tests/run_eval.py prints the top score for every case.
    relevance_threshold: float = 0.74
    score_threshold: float = 0.68

    # --- Serving ------------------------------------------------------------
    # Comma-separated. "*" allows any origin, which is fine for a public,
    # read-only portfolio bot.
    allowed_origins: str = "*"
    max_question_chars: int = 500
    # Per-IP sliding window.
    rate_limit_requests: int = 20
    rate_limit_window_seconds: int = 300

    @property
    def has_api_key(self) -> bool:
        return bool(self.google_api_key.strip())

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
