"""Command-line interface: ``dc2kit validate|preview|migrate``.

Exit codes: 0 on success (or a valid layout for ``validate``), 1 when
validation fails, 2 on I/O or JSON errors.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .migrate import embed_to_v2
from .preview import render_html, render_text
from .validator import validate_layout


def _load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _as_components(data: Any) -> Any:
    """Normalize loaded JSON to a component list when recognizable."""
    if isinstance(data, dict) and isinstance(data.get("components"), list) and "type" not in data:
        return data["components"]
    return data


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        data = _load_json(args.file)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    report = validate_layout(_as_components(data))
    if report.valid:
        print(
            f"OK: valid layout "
            f"({report.total_components} components, {report.total_text_chars} text chars)"
        )
        return 0
    print(
        f"Invalid layout: {report.total_components} components, "
        f"{report.total_text_chars} text chars, {len(report.issues)} issue(s):"
    )
    for issue in report.issues:
        print(f"  {issue.path}: [{issue.code}] {issue.message}")
    return 1


def _cmd_preview(args: argparse.Namespace) -> int:
    try:
        data = _load_json(args.file)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    components = _as_components(data)
    fmt = (args.format or "html").lower()
    if fmt == "text":
        output = render_text(components)
    elif fmt == "html":
        output = render_html(components)
    else:
        print(f"Error: unknown format {fmt!r} (expected html or text)", file=sys.stderr)
        return 2

    if args.out:
        try:
            Path(args.out).write_text(output, encoding="utf-8")
        except OSError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(output)
        if output and not output.endswith("\n"):
            sys.stdout.write("\n")
    return 0


def _cmd_migrate(args: argparse.Namespace) -> int:
    try:
        data = _load_json(args.file)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("Error: embed JSON must be an object", file=sys.stderr)
        return 2
    try:
        layout = embed_to_v2(data)
    except (TypeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    output = json.dumps(layout, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        try:
            Path(args.out).write_text(output, encoding="utf-8")
        except OSError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(output)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dc2kit",
        description="Offline Discord Components V2 validator, migrator, and preview tool.",
    )
    sub = parser.add_subparsers(dest="command")

    p_validate = sub.add_parser("validate", help="Validate a Components V2 layout JSON file")
    p_validate.add_argument("file", help="path to a layout JSON file")
    p_validate.set_defaults(func=_cmd_validate)

    p_preview = sub.add_parser("preview", help="Render a layout as HTML or terminal text")
    p_preview.add_argument("file", help="path to a layout JSON file")
    p_preview.add_argument("--out", help="write output to this file instead of stdout")
    p_preview.add_argument(
        "--format",
        choices=["html", "text"],
        default="html",
        help="output format (default: html)",
    )
    p_preview.set_defaults(func=_cmd_preview)

    p_migrate = sub.add_parser("migrate", help="Convert an embed JSON file to Components V2")
    p_migrate.add_argument("file", help="path to an embed JSON file")
    p_migrate.add_argument("--out", help="write output to this file instead of stdout")
    p_migrate.set_defaults(func=_cmd_migrate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help(sys.stderr)
        return 2
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
