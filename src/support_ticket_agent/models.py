from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Category(str, Enum):
    BILLING = "billing"
    LOGIN_ACCESS = "login_access"
    BUG = "bug"
    SHIPPING = "shipping"
    PRODUCT_QUESTION = "product_question"
    CANCELLATION = "cancellation"
    REFUND = "refund"
    TECHNICAL_SUPPORT = "technical_support"
    ABUSE_RISK = "abuse_risk"
    OTHER = "other"


class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Sentiment(str, Enum):
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    POSITIVE = "positive"


@dataclass(frozen=True)
class Ticket:
    id: str
    customer_name: str
    email: str
    subject: str
    body: str
    channel: str = "email"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def text(self) -> str:
        return f"{self.subject}\n{self.body}".strip()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Ticket":
        return cls(
            id=str(data.get("id") or "local-ticket"),
            customer_name=str(data.get("customer_name") or data.get("name") or "Customer"),
            email=str(data.get("email") or ""),
            subject=str(data.get("subject") or ""),
            body=str(data.get("body") or data.get("message") or ""),
            channel=str(data.get("channel") or "email"),
            metadata=dict(data.get("metadata") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TicketDecision:
    ticket_id: str
    category: Category
    priority: Priority
    sentiment: Sentiment
    summary: str
    reply_draft: str
    action_items: list[str]
    escalation_team: str | None
    confidence: float
    tags: list[str] = field(default_factory=list)
    engine: str = "rules"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["priority"] = self.priority.value
        data["sentiment"] = self.sentiment.value
        data["confidence"] = round(max(0.0, min(1.0, self.confidence)), 2)
        return data
