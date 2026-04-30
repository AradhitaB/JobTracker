#!/bin/sh
set -e

# ── Generate RSA keypair on first boot if keys are missing ────────────────────
mkdir -p /app/keys
if [ ! -f /app/keys/private.pem ]; then
    echo "[entrypoint] Generating RSA-2048 keypair..."
    openssl genrsa -out /app/keys/private.pem 2048 2>/dev/null
    openssl rsa -in /app/keys/private.pem -pubout -out /app/keys/public.pem 2>/dev/null
    chmod 600 /app/keys/private.pem
    echo "[entrypoint] Keys written to /app/keys/"
fi

# ── Run database migrations ───────────────────────────────────────────────────
echo "[entrypoint] Running Alembic migrations..."
alembic upgrade head

exec "$@"
