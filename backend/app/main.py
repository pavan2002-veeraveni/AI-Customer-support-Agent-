"""FastAPI application entry point for CloudPulse AI Customer Support Agent."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, audit, auth, chat, escalations, evaluation, knowledge, refunds, tickets
from app.config import get_settings
from app.database.bootstrap_seed import bootstrap_demo_data_if_empty
from app.database.connection import SessionLocal, init_db
from app.middleware.authentication import require_roles
from app.middleware.security import RateLimitMiddleware, SecurityHeadersMiddleware, register_exception_handlers

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_for_environment()
    init_db()
    if settings.IS_VERCEL:
        with SessionLocal() as db:
            bootstrap_demo_data_if_empty(db)
    yield


is_production = settings.ENVIRONMENT == "production"

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Topic 8 — Production-oriented AI Customer Support Agent with grounded RAG retrieval, "
        "guarded ticket actions, capped idempotent refunds, deterministic escalation policies, "
        "PII redaction, audit logging, and 50-case evaluation."
    ),
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=None if is_production else "/openapi.json",
    lifespan=lifespan,
)

# Middleware stack
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
register_exception_handlers(app)

# API Routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(tickets.router)
app.include_router(refunds.router)
app.include_router(escalations.router)
app.include_router(knowledge.router)
app.include_router(analytics.router)
app.include_router(evaluation.router)
app.include_router(audit.router)


@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "ai_mode": settings.AI_MODE,
        "confidence_threshold": settings.CONFIDENCE_THRESHOLD,
        "refund_cap": settings.REFUND_CAP,
    }


@app.get("/api/settings", tags=["Settings"])
def public_runtime_settings(_user=Depends(require_roles("admin", "agent"))):
    return {
        "ai_mode": settings.AI_MODE,
        "openai_configured": bool(settings.OPENAI_API_KEY),
        "embedding_model": settings.OPENAI_EMBEDDING_MODEL if settings.AI_MODE == "live" else "local-tfidf-v2",
        "chat_model": settings.OPENAI_CHAT_MODEL if settings.AI_MODE == "live" else "local-deterministic-planner",
        "confidence_threshold": settings.CONFIDENCE_THRESHOLD,
        "sentiment_threshold": settings.SENTIMENT_ESCALATION_THRESHOLD,
        "refund_cap": settings.REFUND_CAP,
        "max_failed_attempts": settings.MAX_FAILED_ATTEMPTS,
        "retrieval_top_k": settings.RETRIEVAL_TOP_K,
    }
