"""Retrieval-augmented generation pipeline over Nikhil's portfolio knowledge base.

Flow: load markdown -> split into chunks -> embed -> FAISS index -> retrieve -> ground
the answer in the retrieved passages.

The index is cached on disk and rebuilt only when the knowledge files or the embedding
model change, so restarts are fast and don't burn embedding quota.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import tempfile
import threading
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np

from .config import CACHE_DIR, KNOWLEDGE_DIR, Settings
from .prompts import NO_CONTEXT_REPLY, SYSTEM_PROMPT, USER_PROMPT

log = logging.getLogger(__name__)

TEMP_CACHE_DIR = Path(tempfile.gettempdir()) / "portfolio-rag-cache"

_HEADING_RE = re.compile(r"^##\s+(.*)$", re.MULTILINE)
_TOKEN_RE = re.compile(r"[a-z0-9]+")

# The knowledge base is small and the FAQ file is written as questions, so ordinary
# question words ("what", "does", "his") end up looking rare and therefore meaningful
# to IDF. Dropping them from the *query* keeps scoring on the content words.
_STOPWORDS = frozenset("""
a about also an and any are as at be been build built by can could did do does
for from get give had has have he her him his how i if in into is it its me
more my of on or please show some tell than that the their them there these they
this to told us use used using was we were what when where which who whom why
will with would you your nikhil
""".split())


@dataclass
class Chunk:
    text: str
    source: str
    section: str

    @property
    def label(self) -> str:
        return f"{self.source} > {self.section}" if self.section else self.source


@dataclass
class Retrieved:
    chunk: Chunk
    score: float


class QuotaExceeded(RuntimeError):
    """The provider's free-tier quota is used up for today."""


@dataclass
class Answer:
    answer: str
    sources: list[str]
    grounded: bool
    mode: str  # "generated" or "retrieval-only"


# --------------------------------------------------------------------------- #
# Loading and chunking
# --------------------------------------------------------------------------- #

def load_sections(knowledge_dir: Path) -> list[tuple[str, str, str]]:
    """Return (source, section_title, section_body) for every `##` section."""
    sections: list[tuple[str, str, str]] = []
    for path in sorted(knowledge_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        source = path.stem
        matches = list(_HEADING_RE.finditer(raw))

        if not matches:
            if raw.strip():
                sections.append((source, "", raw.strip()))
            continue

        preamble = raw[: matches[0].start()].strip()
        if preamble:
            sections.append((source, "", preamble))

        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
            body = raw[match.end(): end].strip()
            if body:
                sections.append((source, match.group(1).strip(), body))

    return sections


def split_sections(
    sections: list[tuple[str, str, str]], chunk_size: int, chunk_overlap: int
) -> list[Chunk]:
    """Split each section into chunks, keeping its heading as context."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[Chunk] = []
    for source, section, body in sections:
        header = f"[{source}] {section}".strip()
        for piece in splitter.split_text(body):
            # Prepend the heading so each chunk is self-describing once retrieved.
            text = f"{header}\n{piece}" if header else piece
            chunks.append(Chunk(text=text, source=source, section=section))
    return chunks


# --------------------------------------------------------------------------- #
# Lexical fallback (used when no API key is configured)
# --------------------------------------------------------------------------- #

def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _is_quota_error(exc: Exception) -> bool:
    """Tell a quota breach apart from an ordinary failure, without importing the
    provider's exception hierarchy into the rest of the app."""
    name = type(exc).__name__
    text = str(exc).lower()
    return (
        name == "ResourceExhausted"
        or "429" in text
        or "quota" in text
        or "rate limit" in text
    )


def _is_invalid_argument(exc: Exception) -> bool:
    text = str(exc).lower()
    return type(exc).__name__ == "InvalidArgument" or "invalid argument" in text


class BM25:
    """Minimal BM25 so retrieval still works without an embedding API key.

    BM25 alone only ranks -- its raw scores say nothing about whether the best match
    is actually relevant, so normalising by the peak would score the top document 1.0
    for any query, including nonsense ones. Each score is therefore multiplied by
    *term coverage*: the share of the query's IDF mass the document actually matches.
    Query terms absent from the corpus are weighted at the maximum IDF, so a question
    about something Nikhil has never touched scores near zero and gets filtered out.
    """

    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tokenized = [_tokenize(d) for d in docs]
        self.lengths = [len(t) for t in self.tokenized]
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.counters = [Counter(t) for t in self.tokenized]
        n_docs = len(docs)
        df = Counter()
        for counter in self.counters:
            df.update(counter.keys())
        self.idf = {
            term: math.log(1 + (n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }
        self.max_idf = max(self.idf.values(), default=1.0)

    def scores(self, query: str) -> np.ndarray:
        all_terms = list(dict.fromkeys(_tokenize(query)))
        terms = [t for t in all_terms if t not in _STOPWORDS] or all_terms
        out = np.zeros(len(self.counters), dtype="float32")
        if not terms:
            return out

        # Unknown terms get max IDF so they drag coverage down rather than vanishing.
        weights = {t: self.idf.get(t, self.max_idf) for t in terms}
        total_weight = sum(weights.values()) or 1.0

        coverage = np.zeros(len(self.counters), dtype="float32")
        for i, counter in enumerate(self.counters):
            length = self.lengths[i] or 1
            total = 0.0
            matched = 0.0
            for term in terms:
                tf = counter.get(term, 0)
                if not tf:
                    continue
                matched += weights[term]
                denom = tf + self.k1 * (
                    1 - self.b + self.b * length / (self.avg_len or 1)
                )
                total += self.idf.get(term, 0.0) * tf * (self.k1 + 1) / denom
            out[i] = total
            coverage[i] = matched / total_weight

        peak = float(out.max()) if out.size else 0.0
        if peak > 0:
            out = out / peak
        return out * coverage


# --------------------------------------------------------------------------- #
# Pipeline
# --------------------------------------------------------------------------- #

class RagPipeline:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.chunks: list[Chunk] = []
        self.index = None          # faiss.IndexFlatIP, when embeddings are available
        self.bm25: BM25 | None = None
        self._embeddings = None
        self._llm = None
        self._no_thinking_arg = False
        self._built = False
        self._build_lock = threading.Lock()

    # -- build ------------------------------------------------------------- #

    def ensure_built(self) -> None:
        """Build once, on first use.

        Serverless hosts don't reliably run ASGI lifespan hooks, so the API calls
        this on every request instead of relying on startup. It's a no-op after the
        first call.
        """
        if self._built:
            return
        with self._build_lock:
            if not self._built:
                self.build()
                self._built = True

    def build(self) -> None:
        sections = load_sections(KNOWLEDGE_DIR)
        if not sections:
            raise RuntimeError(f"No markdown knowledge files found in {KNOWLEDGE_DIR}")

        self.chunks = split_sections(
            sections, self.settings.chunk_size, self.settings.chunk_overlap
        )
        log.info("Loaded %d chunks from %d sections", len(self.chunks), len(sections))

        if not self.settings.has_api_key:
            log.warning(
                "GOOGLE_API_KEY is not set - running in retrieval-only mode with "
                "lexical (BM25) search. Set a key to enable generated answers."
            )
            self.bm25 = BM25([c.text for c in self.chunks])
            return

        vectors = self._load_or_create_vectors()
        self._build_faiss(vectors)
        # Keep BM25 around as a safety net if the embedding API fails at query time.
        self.bm25 = BM25([c.text for c in self.chunks])

    def _fingerprint(self) -> str:
        hasher = hashlib.sha256()
        hasher.update(self.settings.embedding_model.encode())
        hasher.update(str(self.settings.chunk_size).encode())
        hasher.update(str(self.settings.chunk_overlap).encode())
        for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
            hasher.update(path.name.encode())
            # Hash the text with newlines normalised, not the raw bytes: a Windows
            # checkout has CRLF and a Linux deploy has LF, and the committed cache
            # must match on both or every cold start re-embeds the corpus.
            hasher.update(path.read_text(encoding="utf-8").encode())
        return hasher.hexdigest()[:16]

    def _load_or_create_vectors(self) -> np.ndarray:
        fingerprint = self._fingerprint()
        # The committed cache first; then a temp dir, which is the only writable
        # place on serverless hosts such as Vercel.
        for directory in (CACHE_DIR, TEMP_CACHE_DIR):
            vec_path = directory / f"{fingerprint}.npy"
            meta_path = directory / f"{fingerprint}.json"
            if vec_path.exists() and meta_path.exists():
                cached = json.loads(meta_path.read_text(encoding="utf-8"))
                if len(cached) == len(self.chunks):
                    log.info("Reusing cached embeddings (%s) from %s", fingerprint, directory)
                    return np.load(vec_path)

        log.warning(
            "No cached embeddings for %s - embedding %d chunks with %s. If this is a "
            "deployment, regenerate the cache locally and commit it.",
            fingerprint, len(self.chunks), self.settings.embedding_model,
        )
        vectors = np.asarray(
            self.embeddings.embed_documents([c.text for c in self.chunks]),
            dtype="float32",
        )
        self._save_cache(fingerprint, vectors)
        return vectors

    def _save_cache(self, fingerprint: str, vectors: np.ndarray) -> None:
        meta = json.dumps([asdict(c) for c in self.chunks], indent=2)
        for directory in (CACHE_DIR, TEMP_CACHE_DIR):
            try:
                directory.mkdir(parents=True, exist_ok=True)
                np.save(directory / f"{fingerprint}.npy", vectors)
                (directory / f"{fingerprint}.json").write_text(meta, encoding="utf-8")
            except OSError as exc:
                log.info("Cache dir %s not writable (%s); trying the next", directory, exc)
                continue
            # Drop stale caches from earlier builds.
            for stale in directory.iterdir():
                if not stale.name.startswith(fingerprint):
                    stale.unlink(missing_ok=True)
            return
        log.warning("Could not write the embedding cache anywhere; continuing in memory")

    def _build_faiss(self, vectors: np.ndarray) -> None:
        import faiss

        vectors = np.ascontiguousarray(vectors, dtype="float32")
        # Normalise so inner product == cosine similarity.
        faiss.normalize_L2(vectors)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        self.index = index

    # -- lazy clients ------------------------------------------------------- #

    @property
    def embeddings(self):
        if self._embeddings is None:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings

            self._embeddings = GoogleGenerativeAIEmbeddings(
                model=self.settings.embedding_model,
                google_api_key=self.settings.google_api_key,
            )
        return self._embeddings

    @property
    def llm(self):
        if self._llm is None:
            from langchain_google_genai import ChatGoogleGenerativeAI

            # Current Gemini flash models think by default, and those tokens come out
            # of max_output_tokens -- leave it low and answers get cut mid-sentence.
            kwargs = {}
            if self.settings.thinking_budget is not None and not self._no_thinking_arg:
                kwargs["thinking_budget"] = self.settings.thinking_budget

            self._llm = ChatGoogleGenerativeAI(
                model=self.settings.chat_model,
                google_api_key=self.settings.google_api_key,
                temperature=self.settings.temperature,
                max_output_tokens=self.settings.max_output_tokens,
                # Fail fast. The client library's default is to retry 429s with the
                # server's suggested backoff, which for a daily quota breach is
                # literally hours -- the browser request just hangs. A visitor
                # should get an honest message in seconds instead.
                max_retries=0,
                timeout=self.settings.request_timeout_seconds,
                **kwargs,
            )
        return self._llm

    def _invoke_llm(self, messages):
        """Call the model, adapting once if it rejects the thinking budget.

        chat_model defaults to a *-latest alias, so the model underneath can change
        without warning, and models disagree about which thinking budgets are legal.
        Rather than pin a version and rot, drop the argument and carry on.
        """
        try:
            return self.llm.invoke(messages)
        except Exception as exc:  # noqa: BLE001
            if self._no_thinking_arg or not _is_invalid_argument(exc):
                raise
            log.warning(
                "%s rejected thinking_budget=%s; retrying without it",
                self.settings.chat_model,
                self.settings.thinking_budget,
            )
            self._no_thinking_arg = True
            self._llm = None
            return self.llm.invoke(messages)

    # -- retrieve ----------------------------------------------------------- #

    def retrieve(self, question: str) -> list[Retrieved]:
        if not self.chunks:
            return []

        scores: np.ndarray
        order: np.ndarray
        k = min(self.settings.top_k, len(self.chunks))

        if self.index is not None:
            try:
                query_vec = np.asarray(
                    [self.embeddings.embed_query(question)], dtype="float32"
                )
                import faiss

                faiss.normalize_L2(query_vec)
                sims, idxs = self.index.search(query_vec, k)
                ranked = [
                    (float(s), int(i)) for s, i in zip(sims[0], idxs[0]) if i >= 0
                ]
                # Gate on the best hit: if even that is weak, the question isn't
                # about Nikhil and we return nothing rather than feeding the model
                # loosely-related chunks it would then try to answer from.
                if not ranked or ranked[0][0] < self.settings.relevance_threshold:
                    return []
                return [
                    Retrieved(chunk=self.chunks[i], score=score)
                    for score, i in ranked
                    if score >= self.settings.score_threshold
                ]
            except Exception:  # noqa: BLE001 - fall back rather than 500
                log.exception("Embedding search failed; falling back to BM25")

        assert self.bm25 is not None
        scores = self.bm25.scores(question)
        order = np.argsort(scores)[::-1][:k]
        # BM25 scores are normalised to a 0-1 peak, so use a lower bar than cosine.
        return [
            Retrieved(chunk=self.chunks[i], score=float(scores[i]))
            for i in order
            if scores[i] >= 0.25
        ]

    # -- answer ------------------------------------------------------------- #

    def answer(self, question: str) -> Answer:
        hits = self.retrieve(question)

        if not hits:
            return Answer(
                answer=NO_CONTEXT_REPLY, sources=[], grounded=False, mode="no-context"
            )

        sources = list(dict.fromkeys(h.chunk.label for h in hits))[
            : self.settings.max_sources_shown
        ]

        if not self.settings.has_api_key:
            body = "\n\n".join(h.chunk.text for h in hits[:3])
            return Answer(
                answer=(
                    "Running without an API key, so here are the most relevant "
                    f"passages from Nikhil's portfolio:\n\n{body}"
                ),
                sources=sources,
                grounded=True,
                mode="retrieval-only",
            )

        context = "\n\n---\n\n".join(h.chunk.text for h in hits)
        messages = [
            ("system", SYSTEM_PROMPT.format(context=context)),
            ("human", USER_PROMPT.format(question=question)),
        ]
        try:
            response = self._invoke_llm(messages)
        except Exception as exc:  # noqa: BLE001
            if _is_quota_error(exc):
                raise QuotaExceeded(str(exc)) from exc
            raise

        text = (response.content or "").strip() if hasattr(response, "content") else ""

        return Answer(
            answer=text or NO_CONTEXT_REPLY,
            sources=sources,
            grounded=bool(text),
            mode="generated",
        )
