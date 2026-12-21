"""CLI subprocess and offline document regression tests."""

import csv
import io
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from faircoil import parse, solve
from faircoil.export import as_csv, as_html, as_json, as_markdown

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "book-club.json"


def cli(*args, data=b""):
    return subprocess.run(
        [sys.executable, "-m", "faircoil", *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        input=data,
        check=False,
        timeout=15,
    )


class CliTests(TestCase):
    def test_root_help_is_chinese_and_keeps_commands(self):
        result = cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("离线多轮分桌工具。".encode(), result.stdout)
        self.assertIn("位置参数：".encode(), result.stdout)
        self.assertIn("选项：".encode(), result.stdout)
        self.assertIn("显示版本号并退出".encode(), result.stdout)
        self.assertIn("plan         生成分桌方案".encode(), result.stdout)
        self.assertIn("verify       核验 JSON 方案".encode(), result.stdout)
        self.assertNotIn(b"show program's version number", result.stdout)

    def test_subcommand_help_is_chinese_and_keeps_options(self):
        for command, headings in (("plan", ("--format", "--output")), ("verify", ("schedule", "--seed"))):
            with self.subTest(command=command):
                result = cli(command, "--help")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("位置参数：".encode(), result.stdout)
                self.assertIn("选项：".encode(), result.stdout)
                self.assertIn("显示此帮助信息并退出".encode(), result.stdout)
                self.assertTrue(all(option.encode() in result.stdout for option in headings))
                self.assertNotIn(b"positional arguments:", result.stdout)
                self.assertNotIn(b"options:", result.stdout)

    def test_version(self):
        self.assertIn(b"faircoil 0.1.0", cli("--version").stdout)

    def test_round_trip_with_overridden_seed(self):
        plan = cli("plan", "-", "--seed", "-16", data=DEMO.read_bytes())
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertEqual(json.loads(plan.stdout)["seed"], -16)
        result = cli("verify", DEMO, "-", "--seed", "-16", data=plan.stdout)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])
        self.assertEqual(cli("verify", DEMO, "-", data=plan.stdout).returncode, 2)

    def test_reproducible_subprocesses(self):
        self.assertEqual(cli("plan", DEMO).stdout, cli("plan", DEMO).stdout)

    def test_output_protection(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "roster.json"
            original = DEMO.read_bytes()
            target.write_bytes(original)
            result = cli("plan", target, "-o", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"refusing", result.stderr)
            self.assertEqual(target.read_bytes(), original)

    def test_file_formats(self):
        with TemporaryDirectory() as folder:
            for fmt in ("csv", "json", "html", "markdown", "md"):
                target = Path(folder) / ("新排班." + fmt)
                result = cli("plan", DEMO, "-o", target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(
                    target.read_bytes().decode("utf-8-sig"),
                    cli("plan", DEMO, "--format", fmt).stdout.decode(),
                )
                if fmt == "csv":
                    self.assertTrue(target.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_readme_quick_start_commands_are_runnable(self):
        guide = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
        with TemporaryDirectory() as folder:
            output = Path(folder)
            commands = (
                (
                    "python -m faircoil plan examples/book-club.json -o schedule.json",
                    ("plan", DEMO, "-o", output / "schedule.json"),
                ),
                (
                    "python -m faircoil plan examples/book-club.json -o schedule.md",
                    ("plan", DEMO, "-o", output / "schedule.md"),
                ),
                (
                    "python -m faircoil verify examples/book-club.json schedule.json",
                    ("verify", DEMO, output / "schedule.json"),
                ),
                (
                    "python -m faircoil plan examples/book-club.json -o tables.html",
                    ("plan", DEMO, "-o", output / "tables.html"),
                ),
                (
                    "python -m faircoil plan examples/book-club.json -o seats.csv",
                    ("plan", DEMO, "-o", output / "seats.csv"),
                ),
            )
            for documented, args in commands:
                with self.subTest(command=documented):
                    self.assertIn(documented, guide)
                    result = cli(*args)
                    self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))

            verification = cli("verify", DEMO, output / "schedule.json")
            self.assertTrue(json.loads(verification.stdout)["valid"])
            self.assertIn(b"# ", (output / "schedule.md").read_bytes())
            self.assertIn(b"<!doctype html>", (output / "tables.html").read_bytes().lower())
            self.assertTrue((output / "seats.csv").read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_bom_is_accepted(self):
        data = b"\xef\xbb\xbf" + DEMO.read_bytes()
        self.assertEqual(cli("plan", "-", data=data).returncode, 0)

    def test_bad_input_is_readable(self):
        for data in (b"\xff", b"{{{", b'{"groups":1,"groups":2}', b'{"participants":[true]}'):
            result = cli("plan", "-", data=data)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"Traceback", result.stderr)
            self.assertTrue(result.stderr.startswith(b"faircoil: "))

    def test_unknown_format_rejected(self):
        result = cli("plan", DEMO, "-o", "invalid.unknown")
        self.assertEqual(result.returncode, 2)

    def test_infeasible_vs_unknown(self):
        failed = cli("plan", ROOT / "examples" / "impossible.json")
        self.assertEqual(failed.returncode, 3)
        self.assertIn(b"infeasible", failed.stderr)
        data = json.loads(DEMO.read_bytes())
        data["node_limit"] = 1
        unknown = cli("plan", "-", data=json.dumps(data).encode())
        self.assertEqual(unknown.returncode, 4)
        self.assertIn(b"feasibility unknown", unknown.stderr)


class ExportTests(TestCase):
    def test_markdown_escapes_user_text_and_disambiguates_duplicate_names(self):
        event = parse(
            {
                "title": "Review | Q1 <script>",
                "participants": [
                    {"id": "left|a", "name": "Same*"},
                    {"id": "right", "name": "Same*"},
                    "Bob",
                ],
                "groups": 1,
            }
        )
        report = as_markdown(solve(event))
        self.assertIn(r"# Review \| Q1 &lt;script&gt;", report)
        self.assertIn(r"Same\* (left\|a)、Same\* (right)、Bob", report)
        self.assertNotIn("<script>", report)

    def test_html_escapes_all_user_fields(self):
        e = parse(
            {
                "title": "</title><script>",
                "groups": 1,
                "participants": [
                    {"id": "<script>", "name": "<b>&"},
                    {"id": "second", "name": "<b>&"},
                ],
            }
        )
        page = as_html(solve(e))
        self.assertNotIn("<script>", page)
        self.assertNotIn("<b>&", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("second", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("https://", page)

    def test_csv_quotes_and_spreadsheet_guard(self):
        e = parse({"participants": [{"id": "=9", "name": "@alert"}, '林,"兰"', "+1"], "groups": 1})
        doc = solve(e)
        rows = list(csv.DictReader(io.StringIO(as_csv(doc))))
        self.assertEqual(rows[0]["id"], "'=9")
        self.assertEqual(rows[0]["name"], "'@alert")
        self.assertEqual(rows[1]["name"], '林,"兰"')
        self.assertEqual(rows[2]["id"], "'+1")
        self.assertEqual(json.loads(as_json(doc))["participants"]["=9"], "@alert")

    def test_demo_artifacts_match_json(self):
        from faircoil import verify

        doc = json.loads((ROOT / "docs" / "plan.json").read_bytes())
        event = parse(json.loads(DEMO.read_bytes()))
        metrics = verify(event, doc)
        self.assertEqual(metrics["new_pairs"], 48)
        self.assertEqual(metrics["repeat_meetings"], 0)
        self.assertEqual(as_html(doc), (ROOT / "docs" / "print.html").read_text(encoding="utf8"))
        self.assertEqual(
            as_csv(doc), (ROOT / "docs" / "assignments.csv").read_bytes().decode("utf-8-sig")
        )
        self.assertEqual(len(list(csv.DictReader(io.StringIO(as_csv(doc))))), 56)
