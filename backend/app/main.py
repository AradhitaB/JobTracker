"""FastAPI application factory."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.models import Base
from app.nlp.loader import load_models
from app.routers import auth, companies, contacts, crawl, email_accounts, h1b, imports, jobs, match, scraper
from app.services.auth_service import ensure_admin_user

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # ── Startup ───────────────────────────────────────────────────────────────
    log.info("Starting JobTracker API")

    # Create all tables (Alembic handles migrations in prod; this is a fallback for dev)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        await ensure_admin_user(db)

    # Load NLP models (spaCy + sentence-transformers) — blocking but one-time
    try:
        import asyncio
        app.state.nlp = await asyncio.get_event_loop().run_in_executor(None, load_models)
    except Exception as exc:
        log.warning("NLP models failed to load — semantic matching disabled", error=str(exc))
        app.state.nlp = None

    log.info("Startup complete")
    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────
    await engine.dispose()
    log.info("Shutdown complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title="JobTracker API",
        version="0.1.0",
        docs_url="/api/docs" if settings.debug else None,
        redoc_url="/api/redoc" if settings.debug else None,
        openapi_url="/api/openapi.json" if settings.debug else None,
        lifespan=lifespan,
    )

    # ── Rate limiting ─────────────────────────────────────────────────────────
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Security headers ──────────────────────────────────────────────────────
    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if not settings.debug:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';"
            )
        return response

    # ── Routers ───────────────────────────────────────────────────────────────
    prefix = "/api"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(jobs.router, prefix=prefix)
    app.include_router(companies.router, prefix=prefix)
    app.include_router(contacts.router, prefix=prefix)
    app.include_router(scraper.router, prefix=prefix)
    app.include_router(imports.router, prefix=prefix)
    app.include_router(match.router, prefix=prefix)
    app.include_router(email_accounts.router, prefix=prefix)
    app.include_router(crawl.router, prefix=prefix)
    app.include_router(h1b.router, prefix=prefix)

    @app.get("/api/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
