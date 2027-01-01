"""Command-line entry point."""

from __future__ import annotations

import argparse
import os
import sys
from typing import TextIO

from git_repo_analyzer import __version__, overview
from git_repo_analyzer.findings import SEVERITIES, severity_rank
from git_repo_analyzer.gitcmd import (
    Git,
    GitCommandError,
    GitNotFoundError,
    NotARepositoryError,
    open_repository,
)
from git_repo_analyzer.report import Report, render_json, render_text

# Exit codes (documented in README.md).
EXIT_OK = 0
EXIT_FINDINGS = 1  # findings at or above --fail-on were reported
EXIT_USAGE = 2  # invalid command-line arguments (argparse)
EXIT_NOT_A_REPO = 3  # path missing, not a directory, or not a Git work tree
EXIT_GIT_MISSING = 4  # git executable not found
EXIT_GIT_FAILED = 5  # a git command failed unexpectedly


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="git-repo-analyzer",
        description=(
            "Analyze a Git repository (read-only) and print a health report: overview, "
            "history, branches, large files and .gitignore checks."
        ),
        epilog=(
            "exit codes: 0 ok, 1 findings at or above --fail-on, 2 usage error, "
            "3 not a Git repository, 4 git not installed, 5 git command failed"
        ),
    )
    parser.add_argument(
        "path", nargs="?", default=".", help="repository path (default: current directory)"
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "-f", "--format", choices=("text", "json"), default="text", help="output format"
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="text format: print only findings and summary"
    )
    parser.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default="auto",
        help="colour text output (auto: only on a terminal and when NO_COLOR is unset)",
    )
    parser.add_argument(
        "--fail-on",
        choices=("never", *SEVERITIES),
        default="never",
        help="exit with status 1 when a finding of this severity or higher exists",
    )
    return parser


def use_color(choice: str, stream: TextIO) -> bool:
    if choice == "always":
        return True
    if choice == "never":
        return False
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def analyze(git: Git, args: argparse.Namespace) -> Report:
    report = Report()
    ov = overview.collect(git)
    report.add("overview", ov.to_dict(), overview.findings(ov))
    return report


def main(argv: list[str] | None = None, stdout: TextIO | None = None) -> int:
    out = stdout or sys.stdout
    err = sys.stderr
    parser = build_parser()
    args = parser.parse_args(argv)
    prog = parser.prog
    try:
        git = open_repository(args.path)
        report = analyze(git, args)
    except GitNotFoundError as exc:
        print(f"{prog}: error: {exc}. Install Git and make sure it is on PATH.", file=err)
        return EXIT_GIT_MISSING
    except (FileNotFoundError, NotADirectoryError, NotARepositoryError) as exc:
        print(f"{prog}: error: {exc}", file=err)
        return EXIT_NOT_A_REPO
    except GitCommandError as exc:
        print(f"{prog}: error: {exc}", file=err)
        return EXIT_GIT_FAILED

    if args.format == "json":
        out.write(render_json(report))
    else:
        out.write(render_text(report, color=use_color(args.color, out), quiet=args.quiet))

    highest = report.highest_severity()
    if (
        args.fail_on != "never"
        and highest is not None
        and severity_rank(highest) >= severity_rank(args.fail_on)
    ):
        return EXIT_FINDINGS
    return EXIT_OK
