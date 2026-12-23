"""UTF-8 command-line interface. Never silently replace a file."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from io import TextIOWrapper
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
        action.add_argument(
            "--lang",
            choices=("en", "zh", "zh-CN"),
            default="en",
            help="用 --lang zh 在标准错误流显示中文摘要；不改变方案内容",
        )
        if name == "plan":
            action.add_argument(
                "--format",
                choices=["json", "csv", "html", "markdown", "md"],
                help="默认按输出文件扩展名选择；未指定文件时为 JSON",
            )
            action.add_argument(
                "-o", "--output", type=Path, help="仅新建文件（默认输出到标准输出）"
            )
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


def _summary(scores: dict[str, Any], rounds: int) -> str:
    return (
        f"核验通过：共 {rounds} 轮，新相遇 {scores['new_pairs']} 对，"
        f"重复相遇 {scores['repeat_meetings']} 次，轮空次数极差 {scores['bye_spread']}。"
    )


def _write_note(text: str) -> None:
    sys.stderr.buffer.write(("faircoil: " + text + "\n").encode("utf-8", "backslashreplace"))


def main(argv: list[str] | None = None) -> int:
    # argparse writes help before parse_args returns. Keep redirected help
    # consistent with our UTF-8 reports on Windows, including legacy locales.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = _parser().parse_args(argv)
    zh = args.lang != "en"
    try:
        event = parse(_load(args.event))
        if args.seed is not None:
            event = replace(event, seed=args.seed)
        if args.command == "verify":
            if args.event == args.schedule == "-":
                raise FairCoilError("only one input can be stdin")
            scores = verify(event, _load(args.schedule))
            sys.stdout.buffer.write(as_json({"valid": True, "quality": scores}).encode())
            if zh:
                _write_note(_summary(scores, event.rounds))
            return 0
        fmt = args.format or (args.output.suffix[1:].lower() if args.output else "json")
        if fmt == "md":
            fmt = "markdown"
        formats = {"json": as_json, "csv": as_csv, "html": as_html, "markdown": as_markdown}
        if fmt not in formats:
            raise FairCoilError(
                "unknown output extension; specify --format json, csv, html or markdown"
            )
        plan = solve(event)
        scores = verify(event, plan)
        payload = formats[fmt](plan).encode(
            "utf-8-sig" if args.output and fmt == "csv" else "utf-8"
        )
        if not args.output:
            sys.stdout.buffer.write(payload)
        else:
            with args.output.open("xb") as stream:
                stream.write(payload)
        if zh:
            _write_note(_summary(scores, event.rounds))
        return 0
    except Impossible as exc:
        message, code = "infeasible: " + str(exc), 3
        if zh:
            message = (
                f"无法分桌：桌位 {event.sizes}、每轮轮空 {event.off} 人与回避条件无法同时满足。"
                f"请检查回避名单和最小桌人数。详情：{exc}"
            )
    except SearchLimit as exc:
        message, code = "search limit: " + str(exc), 4
        if zh:
            message = (
                f"已达搜索上限，尚不能判断是否有解。请调高 node_limit 或更换 --seed。详情：{exc}"
            )
    except FileExistsError as exc:
        message, code = f"refusing to overwrite {exc.filename!r}", 2
        if zh:
            message = f"文件已存在，不会覆盖：{exc.filename!r}。请用 -o 指定新文件名。"
    except (OSError, ValueError, RecursionError) as exc:
        message, code = str(exc), 2
        if zh:
            message = "请检查输入文件、活动配置或输出路径。详情：" + message
    _write_note(message)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
