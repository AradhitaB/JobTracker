# ── Stage 1: dependency + model builder ──────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /build

# System deps needed to compile some Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Pre-download spaCy model
RUN PYTHONPATH=/install/lib/python3.13/site-packages \
    python -m spacy download en_core_web_sm \
        --target /install/lib/python3.13/site-packages

# Pre-download sentence-transformers model (all-MiniLM-L6-v2, ~90 MB)
ENV SENTENCE_TRANSFORMERS_HOME=/models
RUN PYTHONPATH=/install/lib/python3.13/site-packages \
    python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"


# ── Stage 2: lean runtime image ───────────────────────────────────────────────
FROM python:3.13-slim

WORKDIR /app

# openssl is needed by the entrypoint to auto-generate RSA keypair on first boot
RUN apt-get update && apt-get install -y --no-install-recommends \
        openssl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages + pre-downloaded models from builder
COPY --from=builder /install /usr/local
COPY --from=builder /models /models

# Copy application source
COPY . .

# Entrypoint script
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

# Non-root runtime user — created before chown so IDs are stable
RUN useradd -m -u 1000 appuser \
    && mkdir -p /app/keys /data \
    && chown -R appuser:appuser /app /data /models

USER appuser

ENV SENTENCE_TRANSFORMERS_HOME=/models
ENV PYTHONUNBUFFERED=1

EXPOSE 8000
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
