"""Local branches and their upstream (tracking) state."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from git_repo_analyzer.findings import INFO, Finding
from git_repo_analyzer.gitcmd import Git
from git_repo_analyzer.overview import normalize_date

SECTION = "branches"
_LIST_LIMIT = 5

_FORMAT = "%00".join(
    (
        "%(refname:lstrip=2)",
        "%(HEAD)",
        "%(objectname:short)",
        "%(upstream:short)",
        "%(upstream:track,nobracket)",
        "%(committerdate:iso-strict)",
    )
)


@dataclass
class Branch:
    name: str
    current: bool
    commit: str
    upstream: str | None
    upstream_gone: bool = False
    ahead: int = 0
    behind: int = 0
    last_commit_date: str = ""


@dataclass
class Branches:
    branches: list[Branch] = field(default_factory=list)

    @property
    def without_upstream(self) -> list[Branch]:
        return [b for b in self.branches if b.upstream is None]

    def to_dict(self) -> dict[str, Any]:
        return {
            "count": len(self.branches),
            "without_upstream": len(self.without_upstream),
            "branches": [dict(b.__dict__) for b in self.branches],
        }


def parse_track(track: str) -> tuple[bool, int, int]:
    """Parse ``%(upstream:track,nobracket)``: returns (gone, ahead, behind)."""
    if track.strip() == "gone":
        return True, 0, 0
    ahead = re.search(r"ahead (\d+)", track)
    behind = re.search(r"behind (\d+)", track)
    return False, int(ahead.group(1)) if ahead else 0, int(behind.group(1)) if behind else 0


def collect(git: Git) -> Branches:
    result = Branches()
    output = git.out("for-each-ref", f"--format={_FORMAT}", "refs/heads")
    for line in output.splitlines():
        if not line:
            continue
        name, head, commit, upstream, track, date = line.split("\0")
        gone, ahead, behind = parse_track(track)
        result.branches.append(
            Branch(
                name=name,
                current=head.strip() == "*",
                commit=commit,
                upstream=upstream or None,
                upstream_gone=gone,
                ahead=ahead,
                behind=behind,
                last_commit_date=normalize_date(date),
            )
        )
    return result


def _names(branches: list[Branch]) -> str:
    names = [b.name for b in branches[:_LIST_LIMIT]]
    more = len(branches) - len(names)
    return ", ".join(names) + (f" and {more} more" if more else "")


def findings(data: Branches) -> list[Finding]:
    result: list[Finding] = []
    no_upstream = data.without_upstream
    if no_upstream:
        result.append(
            Finding(
                "branch-no-upstream",
                INFO,
                SECTION,
                f"{len(no_upstream)} local branch(es) have no upstream: {_names(no_upstream)}.",
                "Commits on these branches exist only in this clone unless pushed elsewhere. "
                "This is normal for local work; it does not mean the branch is stale.",
                "Push branches you want to keep (git push -u <remote> <branch>).",
            )
        )
    gone = [b for b in data.branches if b.upstream_gone]
    if gone:
        result.append(
            Finding(
                "upstream-gone",
                INFO,
                SECTION,
                f"{len(gone)} branch(es) track an upstream that no longer exists: {_names(gone)}.",
                "The remote branch was deleted (often after a merged pull request), "
                "according to the last fetch.",
                "Delete the local branch if its work is merged, or push it again.",
            )
        )
    for branch in data.branches:
        if branch.current and branch.behind:
            result.append(
                Finding(
                    "current-branch-behind",
                    INFO,
                    SECTION,
                    f"Current branch {branch.name} is {branch.behind} commit(s) behind "
                    f"{branch.upstream}.",
                    "Based on the last fetch; this tool never contacts the remote.",
                    "Pull or rebase before starting new work.",
                )
            )
    return result
