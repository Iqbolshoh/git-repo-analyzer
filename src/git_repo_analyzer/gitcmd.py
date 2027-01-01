"""Thin, read-only wrapper around the ``git`` executable.

Every call uses an argument list (never a shell), a fixed C locale and a set of
``-c`` overrides that stop Git from running repository-configured programs or
writing to the repository while we only read from it.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

# Config overrides applied to every command. A repository's own config could
# otherwise make read-only commands execute programs (core.fsmonitor) or page
# output (core.pager).
SAFE_CONFIG = (
    "core.fsmonitor=false",
    "core.untrackedCache=false",
    "core.pager=cat",
    "core.quotePath=false",
    "color.ui=false",
)

DEFAULT_TIMEOUT = 60


class GitError(Exception):
    """Base class for Git-related failures."""


class GitNotFoundError(GitError):
    """The ``git`` executable is not installed or not on PATH."""


class GitCommandError(GitError):
    """A Git command exited with a nonzero status."""

    def __init__(self, args: list[str], returncode: int, stderr: str) -> None:
        self.args_list = args
        self.returncode = returncode
        self.stderr = stderr.strip()
        detail = self.stderr.splitlines()[-1] if self.stderr else f"exit status {returncode}"
        super().__init__(f"git {' '.join(args)} failed: {detail}")


class NotARepositoryError(GitError):
    """The target path exists but is not inside a Git work tree."""


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str


def _env() -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            # Do not take optional locks / refresh the index during `git status`.
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_PAGER": "cat",
            "PAGER": "cat",
            "LC_ALL": "C",
            "LANG": "C",
        }
    )
    return env


class Git:
    """Runs Git commands against one repository path."""

    def __init__(self, path: str | os.PathLike[str], executable: str = "git") -> None:
        self.path = Path(path)
        self.executable = executable

    def run(
        self,
        *args: str,
        check: bool = True,
        timeout: int = DEFAULT_TIMEOUT,
        input: str | None = None,
    ) -> Result:
        cmd = [self.executable, "-C", str(self.path)]
        for item in SAFE_CONFIG:
            cmd += ["-c", item]
        cmd += list(args)
        try:
            proc = subprocess.run(  # noqa: S603 - argument list, no shell
                cmd,
                input=input.encode("utf-8") if input is not None else None,
                stdin=subprocess.DEVNULL if input is None else None,
                capture_output=True,
                env=_env(),
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise GitNotFoundError(f"'{self.executable}' executable not found on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise GitCommandError(list(args), -1, f"timed out after {timeout}s") from exc
        stdout = proc.stdout.decode("utf-8", errors="replace")
        stderr = proc.stderr.decode("utf-8", errors="replace")
        if check and proc.returncode != 0:
            raise GitCommandError(list(args), proc.returncode, stderr)
        return Result(proc.returncode, stdout, stderr)

    def out(self, *args: str) -> str:
        """Run a command and return stdout without the trailing newline."""
        return self.run(*args).stdout.rstrip("\n")

    def ok(self, *args: str) -> bool:
        """Return True when the command exits with status 0."""
        return self.run(*args, check=False).returncode == 0


def git_version(executable: str = "git") -> str:
    """Return ``git --version`` output, raising GitNotFoundError if missing."""
    return Git(".", executable).out("--version")


def open_repository(path: str | os.PathLike[str], executable: str = "git") -> Git:
    """Validate ``path`` and return a Git runner rooted at its work tree.

    Raises FileNotFoundError, NotADirectoryError, NotARepositoryError,
    GitNotFoundError or GitCommandError.
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"path does not exist: {target}")
    if not target.is_dir():
        raise NotADirectoryError(f"path is not a directory: {target}")
    git = Git(target, executable)
    result = git.run("rev-parse", "--is-inside-work-tree", check=False)
    if result.returncode != 0 or result.stdout.strip() != "true":
        message = result.stderr.strip()
        if "dubious ownership" in message:
            raise GitCommandError(["rev-parse"], result.returncode, message)
        if git.run("rev-parse", "--is-bare-repository", check=False).stdout.strip() == "true":
            raise NotARepositoryError(
                f"bare repositories are not supported (no work tree): {target}"
            )
        raise NotARepositoryError(f"not a Git repository (or any parent): {target}")
    root = git.out("rev-parse", "--show-toplevel")
    return Git(root, executable)
