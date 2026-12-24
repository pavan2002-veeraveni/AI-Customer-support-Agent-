"""Validated tool schemas and safe dispatcher for the customer support agent."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.services.kb import KnowledgeBaseEngine
from app.services.ticket_tools import add_tag, escalate, issue_refund, lookup_ticket


class RetrieveKBArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    k: int = Field(default=3, ge=1, le=5)


class LookupTicketArgs(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)


class AddTagArgs(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    tag: str = Field(..., min_length=1, max_length=48)


class IssueRefundArgs(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    amount: float
    reason: str = Field(..., min_length=2, max_length=500)


class EscalateArgs(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    reason: str = Field(..., min_length=2, max_length=500)


def execute_agent_tool(
    name: str,
    raw_args: dict[str, Any],
    *,
    db: Session,
    kb_engine: KnowledgeBaseEngine,
    trusted_ticket_id: str,
) -> dict[str, Any]:
    """Validate tool arguments with Pydantic and enforce actor_type='agent' restrictions.

    Notice: `trusted_ticket_id` overrides LLM-supplied ticket IDs for mutating actions
    to prevent cross-ticket prompt injection attacks.
    """
    try:
        if name == "retrieve_kb":
            args = RetrieveKBArgs(**raw_args)
            results = kb_engine.search(args.query, k=args.k)
            return {"ok": True, "tool": name, "results": results}

        if name == "lookup_ticket":
            args = LookupTicketArgs(**raw_args)
            if args.ticket_id.strip().upper() != trusted_ticket_id.strip().upper():
                return {
                    "ok": False,
                    "tool": name,
                    "error": "authorization denied: agent may only access the active ticket in context",
                }
            return {"tool": name, **lookup_ticket(db, trusted_ticket_id)}

        if name == "add_tag":
            args = AddTagArgs(ticket_id=trusted_ticket_id, tag=raw_args.get("tag", ""))
            return {"tool": name, **add_tag(db, args.ticket_id, args.tag, actor_type="agent")}

        if name == "issue_refund":
            args = IssueRefundArgs(
                ticket_id=trusted_ticket_id,
                amount=raw_args.get("amount"),
                reason=raw_args.get("reason", "Customer refund request"),
            )
            # Never allow AI agent to pass approved=True!
            return {
                "tool": name,
                **issue_refund(
                    db,
                    args.ticket_id,
                    args.amount,
                    args.reason,
                    approved=False,
                    actor_type="agent",
                ),
            }

        if name == "escalate":
            args = EscalateArgs(
                ticket_id=trusted_ticket_id,
                reason=raw_args.get("reason", "Agent escalation"),
            )
            return {"tool": name, **escalate(db, args.ticket_id, args.reason, actor_type="agent")}

        return {"ok": False, "tool": name, "error": f"unknown tool: {name}"}
    except ValidationError as exc:
        return {"ok": False, "tool": name, "error": f"invalid tool arguments: {exc.errors()}"}
