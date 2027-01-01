"""Commit history: recent commits and an activity summary for a period."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from git_repo_analyzer.findings import INFO, Finding
from git_repo_analyzer.gitcmd import Git
from git_repo_analyzer.overview import normalize_date, parse_date

SECTION = "history"
DEFAULT_COMMITS = 10
DEFAULT_DAYS = 30

_FIELD = "\x1f"
_RECORD = "\x1e"


@dataclass
class Commit:
    short_hash: str
    subject: str
    author: str
    date: str


@dataclass
class History:
    has_commits: bool
    recent: list[Commit] = field(default_factory=list)
    period_days: int = DEFAULT_DAYS
    period_start: str = ""
    commits_in_period: int = 0
    active_days_in_period: int = 0
    authors_in_period: list[dict[str, Any]] = field(default_factory=list)
    authors_total: int = 0
    last_commit_date: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = dict(self.__dict__)
        data["recent"] = [dict(c.__dict__) for c in self.recent]
        return data


def _records(output: str) -> list[list[str]]:
    rows = []
    for record in output.split(_RECORD):
        record = record.strip("\n")
        if record:
            rows.append(record.split(_FIELD))
    return rows


def collect(
    git: Git,
    commits: int = DEFAULT_COMMITS,
    days: int = DEFAULT_DAYS,
    now: datetime | None = None,
) -> History:
    """Analyze history reachable from HEAD.

    The activity period covers commits whose *author* date is within the last
    ``days`` days (relative to ``now``, default: the current time).
    """
    now = now or datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    history = History(
        has_commits=git.ok("rev-parse", "--verify", "--quiet", "HEAD^{commit}"),
        period_days=days,
        period_start=start.isoformat(timespec="seconds"),
    )
    if not history.has_commits:
        return history

    fmt = _FIELD.join(("%h", "%s", "%an", "%aI")) + _RECORD
    if commits > 0:
        for short, subject, author, date in _records(
            git.out("log", f"-n{commits}", f"--format={fmt}", "HEAD")
        ):
            history.recent.append(Commit(short, subject, author, normalize_date(date)))

    # --since filters on committer date; re-filter on author date below. A
    # one-day margin keeps commits whose author date is slightly newer.
    since = (start - timedelta(days=1)).isoformat(timespec="seconds")
    authors: Counter[str] = Counter()
    active_days = set()
    for author, date in _records(
        git.out("log", f"--since={since}", f"--format=%an{_FIELD}%aI{_RECORD}", "HEAD")
    ):
        when = parse_date(date)
        if when < start or when > now:
            continue
        authors[author] += 1
        active_days.add(when.astimezone(timezone.utc).date())
    history.commits_in_period = sum(authors.values())
    history.active_days_in_period = len(active_days)
    history.authors_in_period = [
        {"name": name, "commits": count}
        for name, count in sorted(authors.items(), key=lambda item: (-item[1], item[0]))
    ]

    shortlog = git.out("shortlog", "-s", "-n", "HEAD")
    history.authors_total = len([line for line in shortlog.splitlines() if line.strip()])
    history.last_commit_date = normalize_date(git.out("log", "-1", "--format=%aI", "HEAD"))
    return history


def findings(history: History) -> list[Finding]:
    if not history.has_commits or history.commits_in_period:
        return []
    return [
        Finding(
            "no-recent-activity",
            INFO,
            SECTION,
            f"No commits on HEAD in the last {history.period_days} days "
            f"(last commit: {history.last_commit_date}).",
            "The checked-out branch has had no new work in this period; "
            "other branches may still be active.",
            "Nothing to fix if the project is finished; otherwise check other branches "
            "or use --days to widen the period.",
        )
    ]
