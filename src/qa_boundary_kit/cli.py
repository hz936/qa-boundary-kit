"""Command-line interface for qa-boundary-kit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import SpecError, generate_cases, render


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qa-boundary-kit",
        description="Generate boundary-value test cases from a JSON field spec.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Generate test cases from a spec file.")
    generate.add_argument("spec", help="Path to a JSON spec file, or '-' to read from stdin.")
    generate.add_argument(
        "--format",
        choices=("md", "csv", "json"),
        default="md",
        help="Output format (default: md).",
    )
    generate.add_argument("--output", "-o", help="Write to this file instead of stdout.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw = sys.stdin.read() if args.spec == "-" else Path(args.spec).read_text(encoding="utf-8")
        spec = json.loads(raw)
        text = render(generate_cases(spec), args.format)
    except FileNotFoundError:
        print(f"error: spec file not found: {args.spec}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2
    except SpecError as exc:
        print(f"error: invalid spec: {exc}", file=sys.stderr)
        return 2

    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
