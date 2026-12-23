import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


class ChineseCLI(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "faircoil", *args, "--lang", "zh"],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )

    def test_redirected_help_uses_utf8_even_on_a_legacy_code_page(self):
        for command in ([], ["plan"], ["verify"]):
            with self.subTest(command=command):
                proc = subprocess.run(
                    [sys.executable, "-m", "faircoil", *command, "--help"],
                    cwd=Path(__file__).resolve().parents[1],
                    env={**os.environ, "PYTHONIOENCODING": "cp1252"},
                    capture_output=True,
                    timeout=30,
                )
                self.assertEqual((proc.returncode, proc.stderr), (0, b""))
                self.assertIn("显示此帮助信息并退出", proc.stdout.decode("utf-8"))

    def test_impossible_is_not_timeout(self):
        proc = self.invoke("plan", "examples/impossible.json")
        self.assertEqual(proc.returncode, 3)
        self.assertIn("无法分桌", proc.stderr)
        self.assertNotIn("搜索上限", proc.stderr)
        self.assertEqual(proc.stdout, "")

    def test_verification_keeps_json(self):
        proc = self.invoke("verify", "examples/book-club.json", "docs/plan.json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["valid"])
        self.assertIn(f"新相遇 {report['quality']['new_pairs']} 对", proc.stderr)

    def test_planning_notes_separate_from_data(self):
        proc = self.invoke("plan", "examples/book-club.json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("核验通过", proc.stderr)
        self.assertTrue(json.loads(proc.stdout)["rounds"])
