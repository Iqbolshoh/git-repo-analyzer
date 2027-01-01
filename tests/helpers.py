"""Throwaway Git repositories for tests."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from git_repo_analyzer.cli import main

# Isolate every git call made by the tests (and by the analyzer under test)
# from the developer's own system/global configuration.
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ.pop("NO_COLOR", None)

BASE_DATE = 1_767_225_600  # 2026-01-01T00:00:00Z


class RepoTestCase(unittest.TestCase):
    """Creates a fresh temporary directory per test; ``self.repo`` after init()."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="gra-test-"))
        self.repo = self.tmp / "repo"
        self._tick = 0

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(
        self, *args: str, cwd: Path | None = None, date: int | None = None, check: bool = True
    ) -> str:
        env = dict(os.environ)
        if date is not None:
            stamp = f"@{date} +0000"
            env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd or self.repo,
            env=env,
            capture_output=True,
            text=True,
            check=check,
        )
        return proc.stdout

    def init(self, path: Path | None = None) -> Path:
        path = path or self.repo
        path.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main", cwd=path)
        self.git("config", "user.name", "Test User", cwd=path)
        self.git("config", "user.email", "test@example.com", cwd=path)
        self.git("config", "commit.gpgsign", "false", cwd=path)
        return path

    def write(self, rel: str, content: str | bytes = "x\n") -> Path:
        target = self.repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
        return target

    def commit(
        self,
        message: str,
        files: dict[str, str | bytes] | None = None,
        date: int | None = None,
        author: str | None = None,
    ) -> None:
        for rel, content in (files or {f"file{self._tick}.txt": f"{self._tick}\n"}).items():
            self.write(rel, content)
        self.git("add", "-A")
        self._tick += 1
        args = ["commit", "-q", "-m", message]
        if author:
            args += ["--author", author]
        self.git(*args, date=date if date is not None else BASE_DATE + self._tick * 60)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(list(argv), stdout=out)
        return code, out.getvalue(), err.getvalue()

    def snapshot_git_dir(self) -> dict[str, tuple[int, int]]:
        """Map every file under .git to (size, mtime_ns) to prove read-only runs."""
        result = {}
        for root, _dirs, files in os.walk(self.repo / ".git"):
            for name in files:
                path = Path(root) / name
                stat = path.stat()
                result[str(path.relative_to(self.repo))] = (stat.st_size, stat.st_mtime_ns)
        return result
