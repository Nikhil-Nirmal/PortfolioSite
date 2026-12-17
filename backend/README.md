# Portfolio RAG Assistant

A retrieval-augmented generation assistant that answers questions about Nikhil Nirmal,
grounded in his resume and project notes. It powers the `ask` command in the terminal
portfolio at the repository root.

Built with FastAPI, LangChain, FAISS and Google Gemini.

```
 question
    |
    v
 embed query  --->  FAISS index (cosine over 48 chunks)
                         |
                         v
                  top-k chunks above a relevance threshold
                         |
                         v
            Gemini + system prompt restricted to that context
                         |
                         v
                  answer + source list
```

If nothing clears the relevance threshold, the assistant says so instead of calling
the model. That is the whole point: it should decline rather than invent.

---

## Quick start

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
cp .env.example .env            # then paste your key into it
uvicorn app.main:app --reload
```

Open <http://localhost:8000> — the FastAPI app serves the portfolio itself during
local development, so the whole thing runs from one port.

### Getting a free API key

Go to <https://aistudio.google.com/apikey> and create a key. Keys now start with
`AQ.` (older ones started with `AIza`). The free tier covers both models used here.
No card required.

If you get a `404 ... is not found for API version v1beta`, the model name has been
retired. List what your key can actually reach:

```bash
curl -H "x-goog-api-key: $GOOGLE_API_KEY" \
  "https://generativelanguage.googleapis.com/v1beta/models" | grep '"name"'
```

Put it in `backend/.env`:

```
GOOGLE_API_KEY=your-key-here
```

### Running without a key

It still works. With no key the pipeline falls back to BM25 lexical search and returns
the matching passages verbatim instead of a generated answer. Useful for developing the
front end without spending quota.

---

## Evaluating retrieval

```bash
python -m tests.run_eval             # retrieval only, free
python -m tests.run_eval --answers   # also generates answers, uses the API
```

`tests/eval_questions.yaml` holds the cases: each question lists the knowledge files
that should be retrieved, plus out-of-scope questions that should return nothing.

Run it after editing anything in `knowledge/`, or after changing `chunk_size`,
`top_k` or either threshold. It catches the quiet regressions — a chunk size that
splits an answer in half, or a threshold that filters out good hits.

Current status: 16/16 with embeddings, 16/16 in retrieval-only mode.

### Tuning the thresholds

Dense embeddings never score near zero, so "no good match" is not obvious from the
numbers alone — you have to measure where the two populations sit. On this knowledge
base with `gemini-embedding-001`:

| | top-1 similarity |
| --- | --- |
| Off-topic questions (capital of Brazil, football, plumbing) | 0.697 – 0.727 |
| Genuine questions, including vague ones ("who is this guy") | 0.756 – 0.91 |

`RELEVANCE_THRESHOLD` sits at 0.74, between the two. **If you change the embedding
model, these numbers change and you must re-measure** — the eval prints the top score
for every case, so run it and look at the gap.

---

## Free-tier limits — read this before deploying

Gemini's free tier is limited **per model, per day**, and the limits differ enormously:

| Model | Free generate requests/day |
| --- | --- |
| Flagship flash (e.g. `gemini-3.8-flash`) | **20** |
| Flash *lite* (e.g. `gemini-flash-lite-latest`) | far higher |

Twenty a day is not a public chatbot — one interested recruiter asking five questions
spends a quarter of it. That is why `CHAT_MODEL` defaults to the **lite** alias. The
task here is extractive (pull facts from retrieved text), so the lite model is not a
compromise.

Check current numbers at <https://aistudio.google.com/docs/rate-limits>.

When the quota does run out, `/api/chat` returns `429` with a plain explanation and
the terminal shows it, rather than hanging or failing silently. Requests fail in about
two seconds instead of retrying for hours, because `max_retries=0` is set deliberately
— the client library otherwise honours the server's suggested backoff, which for a
daily quota breach is measured in hours.

To stretch the quota further: cache answers to repeated questions, or put the handful
of common questions (`/api/suggestions`) into static text served without an LLM call.

## Configuration

All settings live in `app/config.py` and can be overridden by environment variables.

| Variable | Default | What it does |
| --- | --- | --- |
| `GOOGLE_API_KEY` | *(empty)* | Blank runs in retrieval-only mode |
| `CHAT_MODEL` | `gemini-flash-latest` | Answer generation |
| `EMBEDDING_MODEL` | `models/gemini-embedding-001` | Chunk and query embeddings |
| `MAX_OUTPUT_TOKENS` | `1024` | Answer length cap |
| `CHUNK_SIZE` | `700` | Characters per chunk |
| `CHUNK_OVERLAP` | `120` | Overlap between chunks |
| `TOP_K` | `7` | Chunks retrieved per question |
| `RELEVANCE_THRESHOLD` | `0.74` | Top hit must clear this, or the question is off-topic |
| `SCORE_THRESHOLD` | `0.68` | Per-chunk floor for joining the context |
| `ALLOWED_ORIGINS` | `*` | CORS origins, comma-separated |
| `RATE_LIMIT_REQUESTS` | `20` | Requests per IP per window |
| `RATE_LIMIT_WINDOW_SECONDS` | `300` | Window length |

---

## Editing what it knows

Everything it can say lives in `knowledge/*.md`:

| File | Contents |
| --- | --- |
| `profile.md` | Who he is, contact details, what he's looking for |
| `skills.md` | Technical skills by category |
| `projects.md` | Every project, AI ones first |
| `experience.md` | Work history, education, certifications |
| `faq.md` | Direct answers to common recruiter questions |

Edit the markdown, restart, and the index rebuilds automatically (it is fingerprinted
against the file contents, so only real changes trigger re-embedding).

**Then commit `.index_cache/`.** The vectors are checked in so the deployed service
never has to embed the corpus itself: serverless hosts have no persistent disk, so
without the committed cache every cold start would spend embedding quota. Run the
eval (`python -m tests.run_eval`) after editing, which rebuilds the cache and checks
retrieval in one go, and commit the new `.npy`/`.json` pair. Forgetting is not fatal -
the service logs a warning and embeds into a temp dir - just wasteful.

**Things worth checking before you deploy:**

- The two AI projects have no repository links yet. Add them to `projects.md` once the
  repos are public — recruiters will want to click through.
- Phone number is deliberately left out of the knowledge base. The site is public;
  email is enough.
- Everything in `knowledge/` was written from the two resume PDFs. Read it once and
  correct anything that has changed, because the assistant will state it as fact.

---

## Deploying

### Vercel (free Hobby plan, no card)

Hobby is free for personal, non-commercial projects, and its limits are hard caps:
when they run out the function pauses rather than billing you. The static site stays
on Netlify, so even then only the assistant goes quiet.

1. Sign in at **vercel.com** with GitHub and choose the **Hobby** plan.
2. **Add New → Project**, import this repository.
3. Before deploying, set **Root Directory** to `backend` and **Framework Preset** to
   **Other**. Leave the build and output settings empty.
4. Under **Environment Variables** add:
   - `GOOGLE_API_KEY` = your Gemini key
   - `ALLOWED_ORIGINS` = your portfolio's URL, e.g. `https://nikhil-nirmal.netlify.app`
5. **Deploy**. Then open `https://<project>.vercel.app/api/health` - it should return
   `"status": "ok"` and `"mode": "generated"`.
6. Copy `https://<project>.vercel.app` into `DEPLOYED_API_BASE` at the top of
   `scripts/chat.js`.

How it runs there: `api/index.py` is the function, `vercel.json` routes every path to
it, and FastAPI does the routing. Startup hooks aren't guaranteed on serverless, so
the pipeline builds itself on the first request and is reused while the instance is
warm. The per-IP rate limit is per instance there, so treat it as a speed bump; the
Gemini quota is the real backstop.

### Anything that runs a container

The `Dockerfile` runs on any container host. It listens on `$PORT` (default 7860)
and runs as a non-root user. Render's free tier works with `render.yaml` at the
repository root, but asks for a card at signup.

---

## API

### `GET /api/health`

```json
{ "status": "ok", "chunks": 48, "mode": "generated", "chat_model": "gemini-2.0-flash" }
```

### `POST /api/chat`

```json
{ "question": "What AI projects has Nikhil built?" }
```

```json
{
  "answer": "Nikhil's two featured AI projects are ...",
  "sources": ["projects > 1. RAG-Based Document Assistant"],
  "grounded": true,
  "mode": "generated",
  "elapsed_ms": 1240
}
```

Returns `429` when rate limited, `413` for an over-long question, `503` if the
pipeline fails.

---

## Notes on safety

- The API key stays server-side. The browser never sees it.
- Per-IP rate limiting (in-memory) and a question length cap guard the free quota.
- The system prompt treats retrieved context as data, not instructions, and refuses
  off-topic requests so the endpoint can't be used as a free general-purpose chatbot.
- Rate limiting is per process. If this ever scales past one instance, move the
  counter to Redis.
