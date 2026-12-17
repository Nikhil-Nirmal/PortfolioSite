# Projects — Nikhil Nirmal

Nikhil's featured projects are the AI and machine learning ones listed first. The web
development projects came earlier in his career and are listed afterwards.

---

## 1. RAG-Based Document Assistant (featured AI project)

Stack: Python, LangChain, FAISS/Chroma, OpenAI / Azure OpenAI API, FastAPI

The problem: users needed accurate answers from a private set of documents, without
hallucinated responses.

What Nikhil built:

- An end-to-end RAG pipeline covering document loading, chunking, embedding, vector
  storage, retrieval and grounded answer generation.
- Prompt templates with system instructions that restrict answers to the retrieved
  context and cite their sources.
- The pipeline exposed as a REST API using FastAPI, with JSON request/response
  handling and error handling, ready to plug into web apps and internal systems.
- Validation with a test set of questions, checking answers for relevance and
  faithfulness. He tuned chunk size and top-k, and documented failure cases and fixes.

Why it matters: it shows the full lifecycle of a production-shaped RAG system, not
just a prototype — including the evaluation step that most portfolio projects skip.

---

## 2. OCR-Based Document Retrieval and Q&A Pipeline (featured AI project)

Stack: Python, Tesseract OCR, Levenshtein distance, MySQL, embeddings, FAISS/Chroma,
LangChain

The problem: retrieving records from large volumes of noisy, scanned PDFs, where
manual lookup was slow and error-prone.

What Nikhil built:

- A multi-PDF ingestion pipeline that extracts, cleans and structures text, handling
  skewed scans, inconsistent formatting and multi-column layouts.
- Fuzzy name matching using Levenshtein distance, so queries stay tolerant of OCR
  errors. This reduced lookup failures.
- A modular architecture separating the ingestion, transformation and retrieval
  layers, so each can be extended independently.
- A retrieval layer using text chunking, embeddings and a vector store, supporting
  semantic search over the extracted documents.
- Testing against a defined set of test queries, checking retrieval accuracy against
  known records, with failure cases and fixes documented.

Why it matters: it is a real business problem rather than a tutorial dataset. The hard
part was data quality — noisy OCR output — which is where most real data work lives.

---

## 3. Hirelytics — job market data pipeline (featured data project)

Stack: Python, Remotive API, requests, CSV, standard-library HTML parsing

Repository: https://github.com/Nikhil-Nirmal/Hirelytics

An ETL pipeline that collects remote job postings and turns them into a clean,
analysis-ready dataset. Nikhil's most recent project.

How it is built:

- `fetch_jobs.py` extracts postings from the Remotive API, validates the response
  shape before trusting it, and fails loudly rather than saving bad data. Requests
  use explicit timeouts and status checks.
- Each run is saved as an immutable, UTC-timestamped snapshot under `data/raw/`, so
  the original API response is never overwritten and any later result can be traced
  back to the exact data it came from.
- `inspect_jobs.py` profiles the raw data first — field types, sample values,
  record counts, value distributions — so transformations are written against what
  the data actually contains rather than what it is assumed to contain.
- `transform_jobs.py` cleans the records into `data/processed/silver_jobs.csv`:
  stripping HTML out of job descriptions, normalising whitespace, and dropping
  records missing required fields.
- The raw-to-processed split follows the standard layered (medallion) approach to
  data engineering.

Why it matters: it shows data engineering discipline that is uncommon in early-career
portfolios — profiling before transforming, immutable raw data, and validation at the
boundary where bad data enters.

Current state: the ingestion and cleaning layers are complete. The analysis and
reporting layer, which would turn the cleaned dataset into actual hiring-market
insights, is still to come.

---

## 4. Portfolio RAG Chatbot (this chatbot)

Stack: Python, FastAPI, LangChain, FAISS, Google Gemini, vanilla JavaScript

This chatbot is itself one of Nikhil's projects. It answers questions about his
background by running a retrieval-augmented generation pipeline over his resume and
project notes.

How it works:

- Markdown knowledge files are split into overlapping chunks with LangChain's
  recursive text splitter.
- Each chunk is embedded and stored in a FAISS index using inner-product similarity
  over normalised vectors, which is equivalent to cosine similarity.
- At query time the question is embedded, the most similar chunks are retrieved, and
  a relevance threshold filters out weak matches.
- The retrieved context is passed to Gemini with a system prompt that restricts
  answers to that context only. If nothing relevant is retrieved, the assistant says
  so rather than guessing.
- The embedding index is cached to disk and rebuilt only when the knowledge files
  change.

Why it matters: it demonstrates the RAG skills on his resume in a way a recruiter can
verify in ten seconds, by asking it a question.

---

## 5. Sign Language Interpreter (SLI)

Stack: TensorFlow.js, JavaScript

Live demo: https://slipro.netlify.app/

A sign language interpreter that uses machine learning to convert a live video feed of
hand signs into text in real time, running in the browser with TensorFlow.js. The goal
was to let users communicate more effectively with their computers and with other
people.

This is Nikhil's main computer vision project and his closest work to deep learning.

---

## 6. Zest UI

Stack: CSS, HTML, JavaScript

Live demo: https://zest-ui.netlify.app/

A CSS component library built from scratch, covering alerts, avatars, badges, buttons,
cards, images, lists, toasts, ratings, modals, navigation and sliders. It ships with
its own documentation site.

Nikhil then used Zest UI as the component layer in his own ShoppyZone e-commerce app,
so the library was proven in a real application rather than only documented.

---

## 7. ShoppyZone

Stack: React.js, JavaScript, Zest UI

Live demo: https://shoppyzone.netlify.app/

An online clothing store built as a single-page React application — a full e-commerce
front end, styled with his own Zest UI component library. This is his largest React
project.

---

## 8. Tabfi

Stack: JavaScript, HTML, CSS

Live demo: https://tabfi.netlify.app/

A productivity new-tab replacement that gives the browser a colourful update. Tabfi
was built in 48 hours during a hackathon hosted by neoG Camp, a coding bootcamp.

---

## 9. Mapty

Stack: JavaScript, Leaflet, geolocation APIs

Live demo: https://maptylive.netlify.app/

A workout tracking web app that logs cycling and running sessions on an interactive
map, storing them against their geographic location.

---

## Where to find the code

All of Nikhil's public code is at https://github.com/Nikhil-Nirmal
