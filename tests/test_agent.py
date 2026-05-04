import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from support_ticket_agent.agent import SupportTicketAgent
from support_ticket_agent.models import Category, Ticket


class SupportTicketAgentTest(unittest.TestCase):
    def test_auto_engine_falls_back_to_rules_when_openai_is_unavailable(self) -> None:
        ticket = Ticket(
            id="T-2001",
            customer_name="Alex",
            email="alex@example.com",
            subject="Cannot log in",
            body="I reset my password twice but still cannot access my account.",
        )

        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}, clear=False):
            decision = SupportTicketAgent(engine="auto").analyze(ticket)

        self.assertEqual(decision.engine, "rules")
        self.assertEqual(decision.category, Category.LOGIN_ACCESS)
