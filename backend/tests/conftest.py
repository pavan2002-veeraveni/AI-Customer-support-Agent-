"""Pytest fixtures providing an isolated SQLite DB and FastAPI TestClient."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

os.environ["AI_MODE"] = "test"
os.environ.pop("OPENAI_API_KEY", None)

from app.config import get_settings  # noqa: E402
from app.database import connection as db_conn  # noqa: E402
from app.database.models import Customer, Ticket, User  # noqa: E402
from app.services.kb import get_kb_engine  # noqa: E402
from app.utils.security_utils import hash_password  # noqa: E402


@pytest.fixture()
def isolated_env(tmp_path: Path):
    """Create a fresh isolated SQLite DB + audit.log + traces dir per test."""
    db_file = tmp_path / "test_support.db"
    audit_file = tmp_path / "audit.log"
    traces_dir = tmp_path / "traces"
    traces_dir.mkdir()

    settings = get_settings()
    orig_audit = settings.AUDIT_LOG_PATH
    orig_traces = settings.TRACES_DIR
    settings.AUDIT_LOG_PATH = audit_file
    settings.TRACES_DIR = traces_dir

    db_conn.reconfigure_engine(f"sqlite:///{db_file.as_posix()}")
    db_conn.init_db()

    with db_conn.SessionLocal() as db:
        admin = User(email="admin@test.example", full_name="Test Admin", password_hash=hash_password("AdminPass123!"), role="admin")
        agent = User(email="agent@test.example", full_name="Test Agent", password_hash=hash_password("AgentPass123!"), role="agent")
        customer_user = User(email="user@test.example", full_name="Test Customer", password_hash=hash_password("UserPass123!"), role="customer")
        cust = Customer(customer_code="CUST-T1", name="Test Corp", email_masked="[EMAIL]", tier="pro")
        db.add_all([admin, agent, customer_user, cust])
        db.flush()

        # 3 prior tickets for stretch memory test + 1 active ticket
        t_prior1 = Ticket(ticket_code="TKT-P01", customer_id=cust.id, subject="Previous API 429 rate limit error", description_redacted="Hit 429 earlier", category="bug", status="resolved")
        t_prior2 = Ticket(ticket_code="TKT-P02", customer_id=cust.id, subject="Invoice VAT receipt setup", description_redacted="VAT help", category="billing", status="resolved")
        t_prior3 = Ticket(ticket_code="TKT-P03", customer_id=cust.id, subject="SAML SSO login redirect issue", description_redacted="SSO help", category="login", status="resolved")
        t_main = Ticket(ticket_code="TKT-901", customer_id=cust.id, subject="Duplicate monthly charge", description_redacted="Charged twice", category="billing", status="open")
        t_high = Ticket(ticket_code="TKT-902", customer_id=cust.id, subject="Large refund request", description_redacted="Refund 250", category="billing", status="open")
        t_att = Ticket(ticket_code="TKT-903", customer_id=cust.id, subject="Failed 3 times", description_redacted="Still broken", category="bug", status="open", failed_attempts=3)
        db.add_all([t_prior1, t_prior2, t_prior3, t_main, t_high, t_att])
        db.commit()

    get_kb_engine(force_reload=True)

    yield {
        "session_factory": db_conn.SessionLocal,
        "audit_file": audit_file,
        "traces_dir": traces_dir,
    }

    db_conn.engine.dispose()
    settings.AUDIT_LOG_PATH = orig_audit
    settings.TRACES_DIR = orig_traces


@pytest.fixture()
def client(isolated_env):
    from app.main import app
    return TestClient(app)
