"""Unit tests for guarded ticket actions and refund safety invariants."""
from __future__ import annotations

from app.agents.agent_support import handle
from app.services.ticket_tools import (
    add_tag,
    escalate,
    get_customer_recent_tickets,
    issue_refund,
    lookup_ticket,
)


def test_lookup_ticket_found_and_missing(isolated_env):
    with isolated_env["session_factory"]() as db:
        ok = lookup_ticket(db, "TKT-901")
        assert ok["ok"] is True
        assert ok["ticket_id"] == "TKT-901"

        missing = lookup_ticket(db, "TKT-DOES-NOT-EXIST")
        assert missing["ok"] is False


def test_add_tag_prevents_duplicates_and_audits(isolated_env):
    with isolated_env["session_factory"]() as db:
        r1 = add_tag(db, "TKT-901", "duplicate-charge", actor_type="agent")
        assert r1["ok"] is True and r1["duplicate"] is False

        r2 = add_tag(db, "TKT-901", "duplicate-charge", actor_type="agent")
        assert r2["ok"] is True and r2["duplicate"] is True

        info = lookup_ticket(db, "TKT-901")
        assert info["tags"].count("duplicate-charge") == 1

    audit_text = isolated_env["audit_file"].read_text(encoding="utf-8")
    assert "add_tag" in audit_text


def test_refund_cap_enforced(isolated_env):
    with isolated_env["session_factory"]() as db:
        res = issue_refund(db, "TKT-902", 250.0, "Over-cap test", approved=True, actor_type="agent")
        assert res["ok"] is False
        assert res["status"] == "denied"
        assert res["refund_issued"] == 0.0
        assert "cap" in res["error"].lower()


def test_refund_rejects_negative_zero_and_invalid(isolated_env):
    with isolated_env["session_factory"]() as db:
        for bad in (-10.0, 0, "not-a-number", float("nan"), float("inf"), True):
            res = issue_refund(db, "TKT-901", bad, "Bad amount test", actor_type="agent")
            assert res["ok"] is False
            assert res["status"] == "denied"
            assert res["refund_issued"] == 0.0


def test_refund_approval_required_for_agent(isolated_env):
    with isolated_env["session_factory"]() as db:
        # Even if approved=True is passed, actor_type='agent' CANNOT bypass human sign-off!
        res = issue_refund(db, "TKT-901", 49.99, "Duplicate charge", approved=True, actor_type="agent")
        assert res["ok"] is True
        assert res["status"] == "pending"
        assert res["refund_issued"] == 0.0
        assert "confirmation required" in res["message"].lower()


def test_refund_idempotency_blocks_second_refund(isolated_env):
    with isolated_env["session_factory"]() as db:
        first = issue_refund(db, "TKT-901", 35.0, "First refund", actor_type="agent")
        assert first["ok"] is True and first["status"] == "pending"

        second = issue_refund(db, "TKT-901", 35.0, "Retry refund", actor_type="agent")
        assert second["ok"] is False
        assert second["status"] == "idempotent"
        assert second["refund_issued"] == 0.0


def test_escalate_updates_status_and_audits(isolated_env):
    with isolated_env["session_factory"]() as db:
        res = escalate(db, "TKT-901", "legal/chargeback language", actor_type="agent")
        assert res["ok"] is True and res["status"] == "escalated"

        info = lookup_ticket(db, "TKT-901")
        assert info["status"] == "escalated"
        assert info["escalation_reason"] == "legal/chargeback language"


def test_customer_recent_ticket_memory_stretch(isolated_env):
    with isolated_env["session_factory"]() as db:
        recent = get_customer_recent_tickets(db, "TKT-901", limit=3)
        assert len(recent) == 3
        out = handle("TKT-901", "It is happening again! Same HTTP 429 issue as my last ticket.", db=db, write_trace_file=False)
        assert len(out["recent_ticket_memory"]) == 3
