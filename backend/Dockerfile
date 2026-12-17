FROM python:3.12-slim

# 7860 is the port Hugging Face Spaces expects. Render, Fly and friends inject
# their own PORT, which overrides this, so one image works on all of them.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=7860

# Hugging Face Spaces runs the container as uid 1000, so everything the app
# writes at run time (the embedding cache) has to be owned by that user.
RUN useradd -m -u 1000 app
WORKDIR /app

COPY --chown=app:app requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app app ./app
COPY --chown=app:app knowledge ./knowledge

# /app itself is created root-owned by WORKDIR, and the app needs to create
# .index_cache inside it on first boot.
RUN mkdir -p /app/.index_cache && chown -R app:app /app

USER app

# Nothing is pre-warmed at build time: embeddings need the API key, which is
# injected at run time. The index is built on first boot and cached in
# .index_cache, so a restart costs no quota.
EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
