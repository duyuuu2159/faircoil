"""All exports are deterministic, network-free and generated entirely in memory."""

from __future__ import annotations

import csv
import json
from collections import Counter
from html import escape
from io import StringIO
from typing import Any


def as_json(plan: dict[str, Any]) -> str:
    return json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _cell(value: str) -> str:
    """Neutralize common spreadsheet formula markers (use JSON for raw IDs)."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) else value


def as_csv(plan: dict[str, Any]) -> str:
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["round", "table", "seat", "id", "name", "status"])
    for r, row in enumerate(plan["rounds"], 1):
        for t, group in enumerate(row["groups"], 1):
            for seat, pid in enumerate(group, 1):
                writer.writerow(
                    [r, t, seat, _cell(pid), _cell(plan["participants"][pid]), "seated"]
                )
        for pid in row["byes"]:
            writer.writerow([r, "", "", _cell(pid), _cell(plan["participants"][pid]), "bye"])
    return stream.getvalue()


def _markdown_cell(value: str) -> str:
    """Keep user-controlled titles and names inside one Markdown table cell."""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\\", "\\\\")
        .replace("|", r"\|")
        .replace("\r", "")
        .replace("\n", "<br>")
        .replace("`", r"\`")
        .replace("*", r"\*")
        .replace("_", r"\_")
        .replace("[", r"\[")
        .replace("]", r"\]")
    )


def as_markdown(plan: dict[str, Any]) -> str:
    """Render tables and byes in a compact, copyable Markdown report."""
    names: dict[str, str] = plan["participants"]
    duplicates = Counter(names.values())

    def label(pid: str) -> str:
        name = _markdown_cell(names[pid])
        return f"{name} ({_markdown_cell(pid)})" if duplicates[names[pid]] > 1 else name

    lines = [
        f"# {_markdown_cell(plan['title'])}",
        "",
        f"- 参与人数：{len(names)}",
        f"- 轮数：{len(plan['rounds'])}",
        f"- 随机种子：{plan.get('seed', 0)}",
        f"- 排桌方式：{_markdown_cell(plan.get('method', 'unknown'))}",
    ]
    quality = plan.get("quality", {})
    if quality:
        lines.extend(
            [
                f"- 新相遇组合：{quality.get('new_pairs', 0)}",
                f"- 重复相遇次数：{quality.get('repeat_meetings', 0)}",
            ]
        )
    for round_number, row in enumerate(plan["rounds"], 1):
        lines.extend(
            [
                "",
                f"## 第 {round_number} 轮",
                "",
                "| 桌号 | 参与者 |",
                "|---:|---|",
            ]
        )
        for table_number, group in enumerate(row["groups"], 1):
            members = "、".join(label(pid) for pid in group)
            lines.append(f"| {table_number} | {members} |")
        if row["byes"]:
            members = "、".join(label(pid) for pid in row["byes"])
            lines.append(f"| 轮空 | {members} |")
    return "\n".join(lines) + "\n"


_STYLE = """
:root{--paper:#faf9f3;--ink:#1e302e;--teal:#025f52;--line:#d1d7cc;--accent:#a13f21}
*{box-sizing:border-box}
body{margin:0;background:#e8e9df;color:var(--ink);font:16px/1.5 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1100px;margin:auto}
section{margin:28px 12px;padding:clamp(16px,5vw,56px);background:var(--paper);box-shadow:0 8px 28px #21312b10}
header,.brand,.row,footer{display:flex;align-items:center;gap:10px;justify-content:space-between;flex-wrap:wrap}
header{border-bottom:2px solid var(--ink);padding-bottom:14px}
.brand{font-weight:750;font-size:20px;letter-spacing:-.06em}
small,.index,footer,.steps span{font:600 12px/1.5 ui-monospace,Consolas,monospace;letter-spacing:.08em}
h1,h2,h3,p{margin:0;overflow-wrap:anywhere}
h1{font-size:clamp(24px,5vw,46px);letter-spacing:-.03em;line-height:1.2;margin:26px 0 10px}
.row{margin-bottom:24px;color:var(--teal)}
h2{font-size:18px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,245px),1fr))}
article{border:1px solid var(--line);background:white;break-inside:avoid;min-width:0;position:relative}
article h3{background:#e1ede2;color:var(--teal);display:flex;align-items:center;gap:10px;padding:10px 16px;font-size:17px}
article h3 b{font-size:28px;line-height:1.2;font-variant-numeric:tabular-nums}
article h3 small{margin-left:auto}
ol{list-style:none;padding:4px 16px;margin:0}
li{display:flex;align-items:baseline;gap:14px;border-top:1px dotted var(--line);padding:10px 0;font-size:19px;font-weight:600;overflow-wrap:anywhere}
li:first-child{border:none}
.index{color:#536961;flex:none}
.bye h3{color:var(--accent);background:#f9e5d7}
footer{margin-top:24px;border-top:1px solid var(--line);padding-top:12px;color:#435951}
.routes article{padding:14px;border:1px dashed #82978e}
.routes h3{padding:0 0 8px;background:none;font-size:20px;display:block}
.steps{display:flex;gap:6px;flex-wrap:wrap}
.steps div{flex:1 0 42px;text-align:center;padding:6px 2px;border-top:2px solid var(--teal);background:#eff5f1}
.steps span{display:block;color:#4b6560}
.steps .off{color:var(--accent);border-color:currentColor;background:#fbece0}
.steps b{font-size:20px}
@page{margin:13mm}
@media print{
body{background:white;color:black;font-size:10pt}
main{max-width:none}
section{background:white;box-shadow:none;margin:0;padding:0;break-before:page}
section:first-child{break-before:auto}
.grid{display:block;columns:2;column-gap:5mm}
article{display:block;width:100%;margin-bottom:4mm;border-color:#82978e}
article h3{border-bottom:1px solid #82978e}
.routes h3{border:none;font-size:13pt;line-height:1.15;padding-bottom:1mm}
.routes article{margin-bottom:2.5mm;padding:2mm}
.steps div{padding:.6mm;line-height:1.15}
.steps b{font-size:13pt}
.steps span{font-size:8pt}
li{padding:1.6mm 0;font-size:12pt}
h1{font-size:21pt;margin:4mm 0 1mm}
.row{margin-bottom:4mm}
footer{margin-top:4mm}
header,.row,h1{break-after:avoid}
}
"""
_MARK = """<svg aria-hidden="true" width="32" height="32" viewBox="0 0 32 32" fill="none">
<circle cx="12" cy="12" r="9" stroke="#025f52" stroke-width="4"/>
<circle cx="20" cy="20" r="9" stroke="#a13f21" stroke-width="4"/>
<path d="M21 12a9 9 0 0 1-9 9" stroke="#025f52" stroke-width="4"/></svg>"""


def as_html(plan: dict[str, Any]) -> str:
    names: dict[str, str] = plan["participants"]
    duplicates = Counter(names.values())
    labels = {
        pid: "<bdi>"
        + escape(name)
        + "</bdi>"
        + (" <small>· " + escape(pid) + "</small>" if duplicates[name] > 1 else "")
        for pid, name in names.items()
    }
    title = escape(plan["title"])
    length = len(plan["rounds"])
    parts = [
        f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>{title} · FairCoil</title><style>{_STYLE}</style></head><body><main>"""
    ]
    routes: dict[str, list[int]] = {pid: [] for pid in names}

    def begin(label: str, heading: str, details: str) -> None:
        parts.append(f"""<section><header><div class="brand">{_MARK}FairCoil</div>
        <small>{label}</small></header><h1>{title}</h1>
        <div class="row"><h2>{heading}</h2><small>{details}</small></div>""")

    def end(page: int) -> None:
        parts.append(
            f"<footer><span>FAIRCOIL / {len(names)} PEOPLE</span>"
            f"<span>{page:02} / {length + 1:02}</span></footer></section>"
        )

    for r, row in enumerate(plan["rounds"], 1):
        begin(
            f"ROUND {r:02} / {length:02}",
            f"第 {r} 轮 · 桌号表",
            f"{len(row['groups'])} TABLES / {len(row['byes'])} BYES",
        )
        parts.append('<div class="grid">')
        for t, group in enumerate([*row["groups"], row["byes"]], 1):
            if not group:
                continue
            bye = t > len(row["groups"])
            label = "<b>休</b> 轮空 · Bye" if bye else f"<b>{t:02}</b> 桌 · Table"
            cls = "bye" if bye else "table"
            parts.append(
                f'<article class="{cls}"><h3>{label}<small>{len(group)} 人</small></h3><ol>'
            )
            for seat, pid in enumerate(group, 1):
                routes[pid].append(0 if bye else t)
                parts.append(
                    f'<li><span class="index">{seat:02}</span><span>{labels[pid]}</span></li>'
                )
            parts.append("</ol></article>")
        parts.append("</div>")
        end(r)
    begin("PERSONAL ROUTES", "个人路线卡 · 沿虚线裁剪", "R = ROUND / 休 = BYE")
    parts.append('<div class="grid routes">')
    for pid, route in routes.items():
        parts.append(f'<article><h3>{labels[pid]}</h3><div class="steps">')
        for r, t in enumerate(route, 1):
            cls, value = ("on", f"{t:02}") if t else ("off", "休")
            parts.append(f'<div class="{cls}"><span>R{r:02}</span><b>{value}</b></div>')
        parts.append("</div></article>")
    parts.append("</div>")
    end(length + 1)
    parts.append("</main></body></html>")
    return "\n".join(parts) + "\n"
