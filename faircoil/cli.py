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


class _ChineseHelpParser(argparse.ArgumentParser):
    """Translate argparse's generated help while preserving its CLI contract."""

    def format_help(self) -> str:
        text = super().format_help()
        for english, chinese in (
            ("positional arguments:", "位置参数："),
            ("options:", "选项："),
            ("show this help message and exit", "显示此帮助信息并退出"),
            ("show program's version number and exit", "显示版本号并退出"),
        ):
            text = text.replace(english, chinese)
        return text


def _parser() -> argparse.ArgumentParser:
    p = _ChineseHelpParser(prog="faircoil", description="离线多轮分桌工具。")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = p.add_subparsers(dest="command", required=True)
    for name, help_text in (("plan", "生成分桌方案"), ("verify", "核验 JSON 方案")):
        action = sub.add_parser(name, help=help_text)
        action.add_argument("event", help="活动 JSON；使用 - 从标准输入读取")
        action.add_argument("--seed", type=_seed, help="覆盖活动中的随机种子")
        if name == "plan":
            action.add_argument(
                "--format",
                choices=["json", "csv", "html", "markdown", "md"],
                help="默认按输出文件扩展名选择；未指定文件时为 JSON",
            )
            action.add_argument("-o", "--output", type=Path, help="仅新建文件（默认输出到标准输出）")
        else:
            action.add_argument("schedule", help="排班 JSON；使用 - 从标准输入读取")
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
