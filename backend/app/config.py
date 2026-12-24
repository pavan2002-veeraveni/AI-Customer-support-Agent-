from __future__ import annotations

import os
from pathlib import Path
from functools import lru_cache

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
REPO_ROOT = BASE_DIR.parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(REPO_ROOT / ".env")


class Settings:
    """Centralized, environment-driven application settings."""

    APP_NAME: str = os.getenv("APP_NAME", "CloudPulse AI Support Agent")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").strip().lower()
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true" and ENVIRONMENT != "production"

    # Database (SQLite for dev/serverless /tmp, PostgreSQL URL supported directly for prod)
    IS_VERCEL: bool = bool(os.getenv("VERCEL"))
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:////tmp/support_agent.db"
        if os.getenv("VERCEL")
        else f"sqlite:///{(BASE_DIR / 'data' / 'support_agent.db').as_posix()}",
    )

    # AI / RAG configuration
    # AI_MODE: "live" (requires OPENAI_API_KEY) or "test" (explicit local deterministic engine)
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    AI_MODE: str = os.getenv("AI_MODE", "live" if os.getenv("OPENAI_API_KEY", "").strip() else "test").lower()
    OPENAI_CHAT_MODEL: str = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
    OPENAI_EMBEDDING_MODEL: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

    RETRIEVAL_TOP_K: int = int(os.getenv("RETRIEVAL_TOP_K", "3"))
    CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.30"))
    SENTIMENT_ESCALATION_THRESHOLD: float = float(os.getenv("SENTIMENT_ESCALATION_THRESHOLD", "-0.60"))
    MAX_AGENT_STEPS: int = int(os.getenv("MAX_AGENT_STEPS", "4"))

    # Financial & escalation guardrails
    REFUND_CAP: float = float(os.getenv("REFUND_CAP", "100.0"))
    MAX_FAILED_ATTEMPTS: int = int(os.getenv("MAX_FAILED_ATTEMPTS", "3"))

    # Security
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY",
        "dev-only-change-in-production-cloudpulse-topic8-jwt-secret-key",
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
    RATE_LIMIT_REQUESTS: int = int(os.getenv("RATE_LIMIT_REQUESTS", "120"))
    RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

    # CORS
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
        ).split(",")
        if origin.strip()
    ]

    # File paths (redirect writable paths to /tmp on Vercel serverless runtime)
    KB_DIR: Path = Path(os.getenv("KB_DIR", str(BASE_DIR / "kb")))
    DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
    TRACES_DIR: Path = Path(os.getenv("TRACES_DIR", "/tmp/traces" if os.getenv("VERCEL") else str(BASE_DIR / "traces")))
    AUDIT_DIR: Path = Path(os.getenv("AUDIT_DIR", "/tmp/audit" if os.getenv("VERCEL") else str(BASE_DIR / "audit")))
    AUDIT_LOG_PATH: Path = Path(
        os.getenv("AUDIT_LOG_PATH", "/tmp/audit/audit.log" if os.getenv("VERCEL") else str(BASE_DIR / "audit" / "audit.log"))
    )
    TICKETS_JSON_PATH: Path = Path(os.getenv("TICKETS_JSON_PATH", str(BASE_DIR / "data" / "tickets.json")))
    EVAL_CASES_PATH: Path = Path(os.getenv("EVAL_CASES_PATH", str(BASE_DIR / "data" / "eval_cases.json")))


    def validate_for_environment(self) -> None:
        """Fail fast in staging/production if unsafe placeholder secrets are configured."""
        if self.ENVIRONMENT in ("staging", "production"):
            secret = (self.JWT_SECRET_KEY or "").strip()
            lowered = secret.lower()
            if len(secret) < 32 or "dev-only" in lowered or "change_me" in lowered:
                raise RuntimeError(
                    f"Unsafe JWT_SECRET_KEY for ENVIRONMENT={self.ENVIRONMENT}. "
                    "Provide a unique random secret of at least 32 characters."
                )
        if self.ENVIRONMENT == "production":
            if "*" in self.CORS_ORIGINS:
                raise RuntimeError("Wildcard CORS_ORIGINS ('*') is not permitted in production.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings.TRACES_DIR.mkdir(parents=True, exist_ok=True)
    settings.AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    settings.KB_DIR.mkdir(parents=True, exist_ok=True)
    return settings
