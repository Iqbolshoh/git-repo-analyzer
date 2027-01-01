"""Command-line entry point."""

from __future__ import annotations

import argparse
import os
import sys
from typing import TextIO

from git_repo_analyzer import (
    __version__,
    branches,
    gitignore_check,
    history,
    large_files,
    overview,
)
from git_repo_analyzer.findings import SEVERITIES, severity_rank
from git_repo_analyzer.gitcmd import (
    Git,
    GitCommandError,
    GitNotFoundError,
    NotARepositoryError,
    open_repository,
)
from git_repo_analyzer.report import Report, render_json, render_text
from git_repo_analyzer.sizes import human_size, parse_size

# Exit codes (documented in README.md).
EXIT_OK = 0
EXIT_FINDINGS = 1  # findings at or above --fail-on were reported
EXIT_USAGE = 2  # invalid command-line arguments (argparse)
EXIT_NOT_A_REPO = 3  # path missing, not a directory, or not a Git work tree
EXIT_GIT_MISSING = 4  # git executable not found
EXIT_GIT_FAILED = 5  # a git command failed unexpectedly


def _non_negative(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an integer: {text!r}") from None
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be 0 or greater: {text!r}")
    return value


def _positive(text: str) -> int:
    value = _non_negative(text)
    if value == 0:
        raise argparse.ArgumentTypeError("must be 1 or greater")
    return value


def _size(text: str) -> int:
    try:
        return parse_size(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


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
        "-n",
        "--commits",
        type=_non_negative,
        default=history.DEFAULT_COMMITS,
        metavar="N",
        help=f"recent commits to list (default: {history.DEFAULT_COMMITS})",
    )
    parser.add_argument(
        "--days",
        type=_positive,
        default=history.DEFAULT_DAYS,
        metavar="N",
        help=f"activity summary period in days (default: {history.DEFAULT_DAYS})",
    )
    parser.add_argument(
        "--threshold",
        type=_size,
        default=large_files.DEFAULT_THRESHOLD,
        metavar="SIZE",
        help=(
            "large-file threshold, binary units: 500K, 5M, 1.5MiB, bytes "
            f"(default: {human_size(large_files.DEFAULT_THRESHOLD)})"
        ),
    )
    parser.add_argument(
        "--top",
        type=_non_negative,
        default=large_files.DEFAULT_TOP,
        metavar="N",
        help=f"largest tracked files to list (default: {large_files.DEFAULT_TOP})",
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

    hist = history.collect(git, commits=args.commits, days=args.days)
    report.add("history", hist.to_dict(), history.findings(hist))

    br = branches.collect(git)
    report.add("branches", br.to_dict(), branches.findings(br))

    large = large_files.collect(git, threshold=args.threshold, top=args.top)
    report.add("large_files", large.to_dict(), large_files.findings(large))

    ignore = gitignore_check.collect(git)
    report.add(
        "gitignore", ignore.to_dict(), gitignore_check.findings(ignore, large.tracked_files > 0)
    )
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
