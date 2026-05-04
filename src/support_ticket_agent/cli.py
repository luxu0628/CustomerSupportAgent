from __future__ import annotations

import argparse
import json
import sys
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, TextIO

from support_ticket_agent.agent import SupportTicketAgent
from support_ticket_agent.models import Ticket


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Customer support ticket triage agent")
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser("analyze", help="Analyze one ticket")
    _add_agent_options(analyze)
    analyze.add_argument("--id", default="local-ticket")
    analyze.add_argument("--customer-name", default="Customer")
    analyze.add_argument("--email", default="")
    analyze.add_argument("--subject", required=True)
    analyze.add_argument("--body", required=True)
    analyze.add_argument("--channel", default="email")

    batch = subparsers.add_parser("batch", help="Analyze JSONL tickets")
    _add_agent_options(batch)
    batch.add_argument("--input", required=True, help="Path to JSONL input")
    batch.add_argument("--output", default=None, help="Path to JSONL output. Defaults to stdout.")

    return parser


def _add_agent_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--engine", choices=("auto", "rules", "openai"), default="auto")
    parser.add_argument("--model", default=None)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    agent = SupportTicketAgent(engine=args.engine, model=args.model)

    if args.command == "analyze":
        ticket = Ticket(
            id=args.id,
            customer_name=args.customer_name,
            email=args.email,
            subject=args.subject,
            body=args.body,
            channel=args.channel,
        )
        _write_json(agent.analyze(ticket).to_dict())
        return 0

    if args.command == "batch":
        return _run_batch(agent, Path(args.input), Path(args.output) if args.output else None)

    raise ValueError(f"Unsupported command: {args.command}")


def _run_batch(agent: SupportTicketAgent, input_path: Path, output_path: Path | None) -> int:
    if output_path:
        temp_path: Path | None = None
        try:
            with (
                input_path.open("r", encoding="utf-8") as input_handle,
                NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=output_path.parent, prefix=f"{output_path.name}.", suffix=".tmp") as temp_handle,
            ):
                temp_path = Path(temp_handle.name)
                _write_batch_output(agent, input_handle, temp_handle)
            temp_path.replace(output_path)
        except Exception:
            if temp_path is not None:
                with suppress(FileNotFoundError):
                    temp_path.unlink()
            raise
    else:
        with input_path.open("r", encoding="utf-8") as input_handle:
            _write_batch_output(agent, input_handle, sys.stdout)
    return 0


def _write_json(data: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def _write_batch_output(agent: SupportTicketAgent, input_handle: TextIO, output_handle: TextIO) -> None:
    for line_number, line in enumerate(input_handle, start=1):
        if not line.strip():
            continue
        try:
            ticket = Ticket.from_dict(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON on line {line_number}: {exc}") from exc

        output_handle.write(json.dumps(agent.analyze(ticket).to_dict(), ensure_ascii=False))
        output_handle.write("\n")


if __name__ == "__main__":
    raise SystemExit(main())
