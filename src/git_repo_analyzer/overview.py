"""Repository overview: root, HEAD, working-tree status and basic counts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from git_repo_analyzer.findings import INFO, WARNING, Finding
from git_repo_analyzer.gitcmd import Git

SECTION = "overview"

# Matches the user:password part of URLs such as https://user:token@host/repo.
_URL_CREDENTIALS = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/@]+@")


def normalize_date(value: str) -> str:
    """Return a Git ISO-8601 date with a numeric offset (newer Git prints ``Z``)."""
    value = value.strip()
    return value[:-1] + "+00:00" if value.endswith("Z") else value


def parse_date(value: str) -> datetime:
    return datetime.fromisoformat(normalize_date(value))


def redact_url(url: str) -> str:
    """Remove embedded credentials from a remote URL before printing it."""
    return _URL_CREDENTIALS.sub(r"\1***@", url)


@dataclass
class WorkingTree:
    staged: int = 0
    unstaged: int = 0
    untracked: int = 0
    conflicted: int = 0

    @property
    def clean(self) -> bool:
        return not (self.staged or self.unstaged or self.untracked or self.conflicted)


@dataclass
class Overview:
    root: str
    git_dir: str
    head_branch: str | None
    head_commit: str | None
    detached: bool
    has_commits: bool
    shallow: bool
    commits_head: int
    commits_all: int
    local_branches: int
    tags: int
    remotes: dict[str, str] = field(default_factory=dict)
    first_commit_date: str | None = None
    last_commit_date: str | None = None
    working_tree: WorkingTree = field(default_factory=WorkingTree)
    object_store_kib: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = dict(self.__dict__)
        data["working_tree"] = dict(self.working_tree.__dict__, clean=self.working_tree.clean)
        return data


def parse_status(output: str) -> WorkingTree:
    """Parse ``git status --porcelain=v1 -z`` output."""
    tree = WorkingTree()
    entries = output.split("\0")
    i = 0
    conflict_codes = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 3:
            continue
        x, y = entry[0], entry[1]
        if x in "RC":
            i += 1  # rename/copy entries are followed by the original path
        code = x + y
        if code == "??":
            tree.untracked += 1
        elif code == "!!":
            continue
        elif code in conflict_codes:
            tree.conflicted += 1
        else:
            if x not in " ?":
                tree.staged += 1
            if y not in " ?":
                tree.unstaged += 1
    return tree


def _count_lines(text: str) -> int:
    return len([line for line in text.splitlines() if line.strip()])


def collect(git: Git) -> Overview:
    root = git.out("rev-parse", "--show-toplevel")
    git_dir = git.out("rev-parse", "--absolute-git-dir")
    has_commits = git.ok("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    symbolic = git.run("symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    head_branch = symbolic.stdout.strip() if symbolic.returncode == 0 else None
    detached = head_branch is None
    head_commit = git.out("rev-parse", "--short", "HEAD") if has_commits else None
    shallow = git.out("rev-parse", "--is-shallow-repository") == "true"

    commits_head = int(git.out("rev-list", "--count", "HEAD")) if has_commits else 0
    any_refs = bool(git.out("for-each-ref", "--count=1", "--format=%(refname)"))
    commits_all = int(git.out("rev-list", "--count", "--all")) if any_refs else 0

    local_branches = _count_lines(git.out("for-each-ref", "--format=%(refname)", "refs/heads"))
    tags = _count_lines(git.out("for-each-ref", "--format=%(refname)", "refs/tags"))

    remotes: dict[str, str] = {}
    for name in git.out("remote").splitlines():
        name = name.strip()
        if not name:
            continue
        url = git.run("remote", "get-url", name, check=False).stdout.strip()
        remotes[name] = redact_url(url)

    first_date = last_date = None
    if has_commits:
        last_date = normalize_date(git.out("log", "-1", "--format=%aI", "HEAD"))
        roots = git.out("rev-list", "--max-parents=0", "HEAD").split()
        dates = [normalize_date(git.out("log", "-1", "--format=%aI", r)) for r in roots]
        first_date = min(dates, key=parse_date) if dates else None

    status = git.run("status", "--porcelain=v1", "-z", "--untracked-files=normal").stdout
    working_tree = parse_status(status)

    object_store_kib = None
    for line in git.out("count-objects", "-v").splitlines():
        key, _, value = line.partition(":")
        if key.strip() in ("size", "size-pack") and value.strip().isdigit():
            object_store_kib = (object_store_kib or 0) + int(value.strip())

    return Overview(
        root=root,
        git_dir=git_dir,
        head_branch=head_branch,
        head_commit=head_commit,
        detached=detached,
        has_commits=has_commits,
        shallow=shallow,
        commits_head=commits_head,
        commits_all=commits_all,
        local_branches=local_branches,
        tags=tags,
        remotes=remotes,
        first_commit_date=first_date,
        last_commit_date=last_date,
        working_tree=working_tree,
        object_store_kib=object_store_kib,
    )


def findings(ov: Overview) -> list[Finding]:
    result: list[Finding] = []
    if not ov.has_commits:
        result.append(
            Finding(
                "no-commits",
                INFO,
                SECTION,
                "The repository has no commits yet.",
                "History, branch and large-file results are empty until the first commit.",
                "Create an initial commit.",
            )
        )
    if ov.detached and ov.has_commits:
        result.append(
            Finding(
                "detached-head",
                INFO,
                SECTION,
                f"HEAD is detached at {ov.head_commit}.",
                "New commits made here belong to no branch and are easy to lose.",
                "Create or switch to a branch before committing (git switch -c <name>).",
            )
        )
    if ov.shallow:
        result.append(
            Finding(
                "shallow-clone",
                INFO,
                SECTION,
                "This is a shallow clone.",
                "Commit counts and history statistics only cover the fetched part of history.",
                "Run git fetch --unshallow for complete numbers.",
            )
        )
    wt = ov.working_tree
    if wt.conflicted:
        result.append(
            Finding(
                "merge-conflicts",
                WARNING,
                SECTION,
                f"{wt.conflicted} file(s) have unresolved merge conflicts.",
                "The repository is in the middle of a merge, rebase or cherry-pick.",
                "Resolve the conflicts and finish (or abort) the operation.",
            )
        )
    changed = wt.staged + wt.unstaged + wt.untracked
    if changed:
        parts = []
        if wt.staged:
            parts.append(f"{wt.staged} staged")
        if wt.unstaged:
            parts.append(f"{wt.unstaged} unstaged")
        if wt.untracked:
            parts.append(f"{wt.untracked} untracked")
        result.append(
            Finding(
                "uncommitted-changes",
                INFO,
                SECTION,
                "Working tree has uncommitted changes: " + ", ".join(parts) + ".",
                "Uncommitted work is not in history and not backed up by any remote.",
                "Commit, stash or discard the changes when you are done.",
            )
        )
    return result
