import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from git_repo_analyzer.findings import INFO, WARNING, Finding
from git_repo_analyzer.report import Report, render_json, render_text
from tests.helpers import RepoTestCase


def finding(code, severity, section="overview"):
    return Finding(code, severity, section, f"{code} message", f"{code} reason", f"{code} fix")


class ReportTests(unittest.TestCase):
    def test_aggregation_counts_and_order(self):
        report = Report()
        report.add("a", {}, [finding("i1", INFO), finding("w1", WARNING)])
        report.add("b", {}, [finding("i2", INFO), finding("w2", WARNING)])
        self.assertEqual(report.counts(), {"info": 2, "warning": 2})
        self.assertEqual(report.highest_severity(), WARNING)
        self.assertEqual([f.code for f in report.sorted_findings()], ["w1", "w2", "i1", "i2"])
        self.assertEqual(list(report.sections), ["a", "b"])

    def test_empty_report(self):
        report = Report()
        self.assertIsNone(report.highest_severity())
        text = render_text(report)
        self.assertIn("No findings.", text)
        self.assertIn("Summary: 0 warnings, 0 info", text)

    def test_text_explains_each_finding(self):
        report = Report()
        report.findings.append(finding("w1", WARNING))
        text = render_text(report, quiet=True)
        self.assertIn("[WARNING] w1 message", text)
        self.assertIn("why: w1 reason", text)
        self.assertIn("fix: w1 fix", text)
        self.assertIn("Summary: 1 warning, 0 info", text)

    def test_json_has_no_score(self):
        report = Report()
        report.findings.append(finding("i1", INFO))
        data = json.loads(render_json(report))
        self.assertEqual(data["summary"], {"counts": {"info": 1, "warning": 0}, "total": 1})
        self.assertNotIn("score", json.dumps(data))
        self.assertEqual(data["findings"][0]["code"], "i1")

    def test_unknown_severity_rejected(self):
        with self.assertRaises(ValueError):
            finding("x", "critical")


class TextRenderingTests(RepoTestCase):
    def test_full_text_report(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "gone.bin": b"\0" * 10, "a.txt": "a"})
        self.commit("two")
        clone = self.tmp / "clone"
        self.git("clone", "-q", self.repo.as_uri(), str(clone), cwd=self.tmp)
        self.git("config", "user.name", "T", cwd=clone)
        self.git("config", "user.email", "t@example.com", cwd=clone)
        self.commit("three on origin")
        self.git("fetch", "-q", cwd=clone)
        self.git("commit", "-q", "--allow-empty", "-m", "local", cwd=clone)
        (clone / "gone.bin").unlink()
        sub = self.tmp / "sub"
        self.init(sub)
        self.git("commit", "-q", "--allow-empty", "-m", "s", cwd=sub)
        head = self.git("rev-parse", "HEAD", cwd=sub).strip()
        self.git("update-index", "--add", "--cacheinfo", f"160000,{head},ext/sub", cwd=clone)
        self.repo = clone
        code, out, _ = self.run_cli(str(clone))
        self.assertEqual(code, 0)
        self.assertIn("origin/main (ahead 1, behind 1)", out)
        self.assertIn("gone.bin (missing on disk)", out)
        self.assertIn("Missing on disk", out)
        self.assertIn("Submodules skipped", out)
        self.assertIn("Remotes", out)

        self.git("checkout", "-q", "--detach", "HEAD~1", cwd=clone)
        _, out, _ = self.run_cli(str(clone))
        self.assertIn("HEAD                detached @", out)

    def test_empty_repository_text(self):
        self.init()
        _, out, _ = self.run_cli(str(self.repo))
        self.assertIn("main (no commits yet)", out)
        self.assertIn("No commits yet.", out)
        self.assertIn("No local branches yet.", out)
        self.assertIn("Remotes             none", out)

    def test_module_entry_point(self):
        src = Path(__file__).resolve().parent.parent / "src"
        env = dict(os.environ, PYTHONPATH=str(src))
        proc = subprocess.run(
            [sys.executable, "-m", "git_repo_analyzer", "--version"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("git-repo-analyzer", proc.stdout)
