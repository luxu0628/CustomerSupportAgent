from __future__ import annotations

import os
from typing import Any

try:
    from fastapi import FastAPI
    from pydantic import BaseModel, Field
except ImportError as exc:
    raise RuntimeError("Install API dependencies with: pip install -e .[api]") from exc

from support_ticket_agent.agent import SupportTicketAgent
from support_ticket_agent.models import Ticket


class TicketRequest(BaseModel):
    id: str = Field(default="api-ticket")
    customer_name: str = Field(default="Customer")
    email: str = Field(default="")
    subject: str
    body: str
    channel: str = Field(default="email")
    metadata: dict[str, Any] = Field(default_factory=dict)


app = FastAPI(title="Customer Ticket Agent", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "engine": os.getenv("SUPPORT_AGENT_ENGINE", "auto"),
    }


@app.post("/tickets/analyze")
def analyze_ticket(request: TicketRequest) -> dict[str, Any]:
    ticket = Ticket.from_dict(request.model_dump())
    decision = SupportTicketAgent().analyze(ticket)
    return decision.to_dict()
