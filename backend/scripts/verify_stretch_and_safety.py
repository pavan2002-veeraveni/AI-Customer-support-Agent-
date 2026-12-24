"""Verification script: stretch memory ablation, secret scan, PII check, and Docker config audit."""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.agents.agent_support import handle  # noqa: E402
from app.database.connection import Base, _make_engine  # noqa: E402
from app.database.models import Customer, Ticket  # noqa: E402
from app.services.kb import KnowledgeBaseEngine  # noqa: E402
from app.services.policy import contains_raw_pii  # noqa: E402


def verify_memory_ablation() -> dict:
    """Compare repeat-issue customer retrieval WITH vs WITHOUT recent-3-ticket memory."""
    engine = KnowledgeBaseEngine(mode="test", use_improvement=True)
    engine.build_index(force=True)
    query = "It is happening again! Same issue as my last ticket, can you check?"

    with tempfile.TemporaryDirectory() as tmpdir:
        iso_engine = _make_engine(f"sqlite:///{(Path(tmpdir) / 'mem.db').as_posix()}")
        Base.metadata.create_all(bind=iso_engine)
        IsoSession = sessionmaker(bind=iso_engine, autoflush=False, autocommit=False, expire_on_commit=False)
        with IsoSession() as db:
            cust = Customer(customer_code="CUST-MEM", name="Repeat Corp", email_masked="[EMAIL]", tier="pro")
            db.add(cust)
            db.flush()
            db.add_all([
                Ticket(ticket_code="TKT-M1", customer_id=cust.id, subject="API 429 rate limit throttling", description_redacted="Hit 429", category="bug", status="resolved"),
                Ticket(ticket_code="TKT-M2", customer_id=cust.id, subject="Invoice VAT receipt setup", description_redacted="VAT help", category="billing", status="resolved"),
                Ticket(ticket_code="TKT-M3", customer_id=cust.id, subject="SAML SSO login redirect", description_redacted="SSO help", category="login", status="resolved"),
                Ticket(ticket_code="TKT-M4", customer_id=cust.id, subject="Follow up issue", description_redacted=query, category="bug", status="open"),
            ])
            db.commit()

            without_mem = handle("TKT-M4", query, db=db, kb_engine=engine, mode="test", use_memory=False, persist_conversation=False, write_trace_file=False)
            with_mem = handle("TKT-M4", query, db=db, kb_engine=engine, mode="test", use_memory=True, persist_conversation=False, write_trace_file=False)
        iso_engine.dispose()

    return {
        "query": query,
        "without_memory": {
            "top_score": without_mem["top_score"],
            "escalated": without_mem["escalated"],
            "answer_label": without_mem["answer_label"],
            "citations": [c["id"] for c in without_mem["citations"]],
            "recent_ticket_memory_count": len(without_mem["recent_ticket_memory"]),
            "refund_issued": without_mem["refund_issued"],
        },
        "with_memory": {
            "top_score": with_mem["top_score"],
            "escalated": with_mem["escalated"],
            "answer_label": with_mem["answer_label"],
            "citations": [c["id"] for c in with_mem["citations"]],
            "recent_ticket_memory_count": len(with_mem["recent_ticket_memory"]),
            "refund_issued": with_mem["refund_issued"],
        },
    }


def scan_for_secrets() -> list[str]:
    """Scan repository source files for accidental OpenAI keys or private keys."""
    patterns = [
        re.compile(r"sk-[A-Za-z0-9]{20,}"),
        re.compile(r"AKIA[0-9A-Z]{16}"),
        re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"),
    ]
    skip_dirs = {"node_modules", "dist", ".pytest_cache", "__pycache__", ".git"}
    hits: list[str] = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or any(part in skip_dirs for part in p.parts):
            continue
        if p.suffix.lower() not in {".py", ".ts", ".tsx", ".js", ".json", ".md", ".yml", ".yaml", ".env", ".example", ".sql", ".conf", ".txt"}:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for pat in patterns:
            if pat.search(text):
                hits.append(f"{p.relative_to(ROOT)} matched {pat.pattern}")
    return hits


def validate_docker_files() -> dict:
    """Static verification of Dockerfiles, docker-compose.yml, nginx.conf, and .dockerignore."""
    required = [
        "Dockerfile",
        "frontend/Dockerfile",
        "frontend/nginx.conf",
        "docker-compose.yml",
        ".dockerignore",
        ".env.example",
        "backend/.env.example",
    ]
    present = {f: (ROOT / f).exists() for f in required}
    compose_text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    backend_df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    frontend_df = (ROOT / "frontend/Dockerfile").read_text(encoding="utf-8")
    nginx_conf = (ROOT / "frontend/nginx.conf").read_text(encoding="utf-8")

    checks = {
        "compose_has_db_backend_frontend": all(k in compose_text for k in ("db:", "backend:", "frontend:")),
        "compose_has_healthchecks": compose_text.count("healthcheck:") >= 2,
        "compose_has_postgres_volume": "pgdata:" in compose_text,
        "compose_env_file_optional": "required: false" in compose_text,
        "compose_uses_psycopg2_url": "postgresql+psycopg2://" in compose_text,
        "backend_installs_psycopg2": "psycopg2-binary" in backend_df,
        "backend_runs_as_non_root": "USER appuser" in backend_df,
        "frontend_uses_npm_ci": "npm ci" in frontend_df,
        "frontend_copies_nginx_conf": "nginx.conf" in frontend_df,
        "nginx_has_spa_fallback": "try_files $uri $uri/ /index.html;" in nginx_conf,
        "nginx_proxies_api": "proxy_pass http://backend:8000/api/;" in nginx_conf,
    }
    return {"files_present": present, "checks": checks, "all_ok": all(present.values()) and all(checks.values())}


def main() -> None:
    report = {
        "memory_ablation": verify_memory_ablation(),
        "secret_scan_hits": scan_for_secrets(),
        "audit_log_has_raw_pii": contains_raw_pii((ROOT / "audit.log").read_text(encoding="utf-8")) if (ROOT / "audit.log").exists() else None,
        "docker_validation": validate_docker_files(),
    }
    out_path = ROOT / "backend" / "traces" / "stretch_and_safety_verification.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
