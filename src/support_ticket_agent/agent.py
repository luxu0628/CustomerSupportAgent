from __future__ import annotations

import json
import os
from typing import Any

from support_ticket_agent.models import Category, Priority, Sentiment, Ticket, TicketDecision
from support_ticket_agent.rules import analyze_with_rules


SYSTEM_PROMPT = """You are a customer support ticket triage agent.
Return a structured decision for the ticket. Be concise, operational, and safe.
Do not promise refunds, compensation, legal outcomes, or account access before human verification.
Escalate payment risk, account access risk, abuse, legal threats, production outages, and security issues."""


class SupportTicketAgent:
    def __init__(
        self,
        engine: str | None = None,
        model: str | None = None,
        allow_fallback: bool = True,
    ) -> None:
        self.engine = (engine or os.getenv("SUPPORT_AGENT_ENGINE") or "auto").lower()
        self.model = model or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
        self.allow_fallback = allow_fallback

    def analyze(self, ticket: Ticket | dict[str, Any]) -> TicketDecision:
        normalized_ticket = ticket if isinstance(ticket, Ticket) else Ticket.from_dict(ticket)

        if self.engine == "rules":
            return analyze_with_rules(normalized_ticket)
        if self.engine == "openai":
            return self._analyze_with_openai_or_raise(normalized_ticket)
        if self.engine != "auto":
            raise ValueError("engine must be one of: auto, rules, openai")

        try:
            return self._analyze_with_openai_or_raise(normalized_ticket)
        except Exception:
            if not self.allow_fallback:
                raise
            return analyze_with_rules(normalized_ticket)

    def _analyze_with_openai_or_raise(self, ticket: Ticket) -> TicketDecision:
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not configured")

        try:
            from openai import OpenAI
            from pydantic import BaseModel, Field
        except ImportError as exc:
            raise RuntimeError("Install optional dependencies with: pip install -e .[openai]") from exc

        class AITicketDecision(BaseModel):
            category: str = Field(description="One category value from the supported taxonomy.")
            priority: str = Field(description="low, normal, high, or urgent.")
            sentiment: str = Field(description="negative, neutral, or positive.")
            summary: str = Field(description="One sentence summary of the customer's issue.")
            reply_draft: str = Field(description="A safe support reply draft in the ticket language.")
            action_items: list[str] = Field(description="Concrete next actions for support staff.")
            escalation_team: str | None = Field(description="Suggested escalation team, or null.")
            confidence: float = Field(ge=0, le=1, description="Confidence from 0 to 1.")
            tags: list[str] = Field(description="Machine-friendly tags.")

        client = OpenAI()
        payload = {
            "ticket": ticket.to_dict(),
            "supported_categories": [item.value for item in Category],
            "supported_priorities": [item.value for item in Priority],
            "supported_sentiments": [item.value for item in Sentiment],
        }

        response = client.responses.parse(
            model=self.model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            text_format=AITicketDecision,
        )
        parsed = response.output_parsed
        if parsed is None:
            raise RuntimeError("OpenAI response did not include parsed output")

        return TicketDecision(
            ticket_id=ticket.id,
            category=_enum_or_default(Category, parsed.category, Category.OTHER),
            priority=_enum_or_default(Priority, parsed.priority, Priority.NORMAL),
            sentiment=_enum_or_default(Sentiment, parsed.sentiment, Sentiment.NEUTRAL),
            summary=parsed.summary,
            reply_draft=parsed.reply_draft,
            action_items=parsed.action_items,
            escalation_team=parsed.escalation_team,
            confidence=float(parsed.confidence),
            tags=parsed.tags,
            engine="openai",
        )


def _enum_or_default(enum_type: type[Category] | type[Priority] | type[Sentiment], value: str, default: Any) -> Any:
    try:
        return enum_type(value)
    except ValueError:
        return default
