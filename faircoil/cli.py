"""UTF-8 command-line interface. Never silently replace a file."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from . import FairCoilError, Impossible, SearchLimit, __version__, parse, solve, verify
from .export import as_csv, as_html, as_json, as_markdown


def _seed(value: str) -> int:
    result = int(value)
    if not -(2**31) <= result < 2**31:
        raise argparse.ArgumentTypeError("expected a signed 32-bit integer")
    return result


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="faircoil", description="Offline multi-round table planner.")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = p.add_subparsers(dest="command", required=True)
    for name, help_text in (("plan", "create a schedule"), ("verify", "audit a JSON schedule")):
        action = sub.add_parser(name, help=help_text)
        action.add_argument("event", help="event JSON, or - for stdin")
        action.add_argument("--seed", type=_seed, help="override event seed")
        if name == "plan":
            action.add_argument(
                "--format",
                choices=["json", "csv", "html", "markdown", "md"],
                help="default: output suffix or JSON",
            )
            action.add_argument("-o", "--output", type=Path, help="new file only (default: stdout)")
        else:
            action.add_argument("schedule", help="schedule JSON, or - for stdin")
    return p


def _object(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise FairCoilError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _load(path: str) -> Any:
    raw = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_object)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        event = parse(_load(args.event))
        if args.seed is not None:
            event = replace(event, seed=args.seed)
        if args.command == "verify":
            if args.event == args.schedule == "-":
                raise FairCoilError("only one input can be stdin")
            scores = verify(event, _load(args.schedule))
            sys.stdout.buffer.write(as_json({"valid": True, "quality": scores}).encode())
            return 0
        fmt = args.format or (args.output.suffix[1:].lower() if args.output else "json")
        if fmt == "md":
            fmt = "markdown"
        formats = {"json": as_json, "csv": as_csv, "html": as_html, "markdown": as_markdown}
        if fmt not in formats:
            raise FairCoilError("unknown output extension; specify --format json, csv, html or markdown")
        plan = solve(event)
        verify(event, plan)
        payload = formats[fmt](plan).encode(
            "utf-8-sig" if args.output and fmt == "csv" else "utf-8"
        )
        if not args.output:
            sys.stdout.buffer.write(payload)
        else:
            with args.output.open("xb") as stream:
                stream.write(payload)
        return 0
    except Impossible as exc:
        message, code = "infeasible: " + str(exc), 3
    except SearchLimit as exc:
        message, code = "search limit: " + str(exc), 4
    except FileExistsError as exc:
        message, code = f"refusing to overwrite {exc.filename!r}", 2
    except (OSError, ValueError, RecursionError) as exc:
        message, code = str(exc), 2
    sys.stderr.buffer.write(("faircoil: " + message + "\n").encode("utf-8", "backslashreplace"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
