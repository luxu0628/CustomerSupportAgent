import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from support_ticket_agent.cli import main


class CliBatchTest(unittest.TestCase):
    def test_batch_writes_one_decision_per_line(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            input_path = temp_path / "tickets.jsonl"
            output_path = temp_path / "decisions.jsonl"
            input_path.write_text(
                "\n".join(
                    (
                        json.dumps(
                            {
                                "id": "T-1",
                                "customer_name": "Alex",
                                "email": "alex@example.com",
                                "subject": "Cannot log in",
                                "body": "I reset my password twice but still cannot access my account.",
                            },
                            ensure_ascii=False,
                        ),
                        json.dumps(
                            {
                                "id": "T-2",
                                "customer_name": "王琳",
                                "email": "lin@example.com",
                                "subject": "重复扣费",
                                "body": "我本月被扣了两次费用，请尽快退款。",
                            },
                            ensure_ascii=False,
                        ),
                    )
                )
                + "\n",
                encoding="utf-8",
            )

            exit_code = main(["batch", "--engine", "rules", "--input", str(input_path), "--output", str(output_path)])

            self.assertEqual(exit_code, 0)
            lines = output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["ticket_id"], "T-1")
            self.assertEqual(json.loads(lines[1])["category"], "refund")

    def test_batch_reports_invalid_json_line_number(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            input_path = temp_path / "tickets.jsonl"
            output_path = temp_path / "decisions.jsonl"
            input_path.write_text(
                '{"id":"T-1","subject":"hello","body":"world"}\n{"id":"T-2"\n',
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "line 2"):
                main(["batch", "--engine", "rules", "--input", str(input_path), "--output", str(output_path)])
            self.assertFalse(output_path.exists())
