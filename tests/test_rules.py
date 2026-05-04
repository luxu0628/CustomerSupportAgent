import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from support_ticket_agent.agent import SupportTicketAgent
from support_ticket_agent.models import Category, Priority, Ticket


class RuleEngineTest(unittest.TestCase):
    def test_refund_ticket_is_high_priority_billing_escalation(self) -> None:
        ticket = Ticket(
            id="T-1",
            customer_name="王琳",
            email="lin@example.com",
            subject="重复扣费",
            body="我本月被扣了两次费用，请尽快退款。",
        )

        decision = SupportTicketAgent(engine="rules").analyze(ticket)

        self.assertEqual(decision.category, Category.REFUND)
        self.assertEqual(decision.priority, Priority.HIGH)
        self.assertEqual(decision.escalation_team, "billing")
        self.assertIn("避免在人工确认前承诺退款。", decision.action_items)

    def test_login_issue_goes_to_account_security(self) -> None:
        ticket = Ticket(
            id="T-2",
            customer_name="Alex",
            email="alex@example.com",
            subject="Cannot log in",
            body="I reset my password twice but still cannot access my account.",
        )

        decision = SupportTicketAgent(engine="rules").analyze(ticket)

        self.assertEqual(decision.category, Category.LOGIN_ACCESS)
        self.assertEqual(decision.priority, Priority.HIGH)
        self.assertEqual(decision.escalation_team, "account-security")

    def test_product_question_is_low_priority(self) -> None:
        ticket = Ticket(
            id="T-3",
            customer_name="Ming",
            email="ming@example.com",
            subject="套餐价格",
            body="请问企业套餐是否支持单点登录？谢谢。",
        )

        decision = SupportTicketAgent(engine="rules").analyze(ticket)

        self.assertEqual(decision.category, Category.PRODUCT_QUESTION)
        self.assertEqual(decision.priority, Priority.LOW)


if __name__ == "__main__":
    unittest.main()
