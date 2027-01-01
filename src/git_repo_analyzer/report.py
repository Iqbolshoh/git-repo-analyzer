"""Aggregate analyzer results and render them as text or JSON."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from git_repo_analyzer import __version__
from git_repo_analyzer.findings import SEVERITIES, WARNING, Finding, severity_rank
from git_repo_analyzer.sizes import human_size


@dataclass
class Report:
    """Analyzer data per section plus every finding, in section order."""

    sections: dict[str, dict[str, Any]] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    def add(self, name: str, data: dict[str, Any], findings: list[Finding]) -> None:
        self.sections[name] = data
        self.findings.extend(findings)

    def counts(self) -> dict[str, int]:
        counts = {severity: 0 for severity in SEVERITIES}
        for finding in self.findings:
            counts[finding.severity] += 1
        return counts

    def highest_severity(self) -> str | None:
        if not self.findings:
            return None
        return max((f.severity for f in self.findings), key=severity_rank)

    def sorted_findings(self) -> list[Finding]:
        # Warnings first, otherwise keep analyzer order (stable sort).
        return sorted(self.findings, key=lambda f: -severity_rank(f.severity))

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool": {"name": "git-repo-analyzer", "version": __version__},
            "sections": self.sections,
            "summary": {"counts": self.counts(), "total": len(self.findings)},
            "findings": [f.to_dict() for f in self.sorted_findings()],
        }


def render_json(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"


# --------------------------------------------------------------------------- text


class Style:
    """ANSI styling that collapses to plain text when colour is off."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)

    def severity(self, severity: str) -> str:
        label = severity.upper()
        return self._wrap("33;1" if severity == WARNING else "36", label)


def _kv(style: Style, rows: list[tuple[str, str]]) -> list[str]:
    width = max((len(key) for key, _ in rows), default=0)
    return [f"  {style.dim(key.ljust(width))}  {value}" for key, value in rows]


def _render_overview(data: dict[str, Any], style: Style) -> list[str]:
    wt = data["working_tree"]
    if data["head_branch"]:
        head = data["head_branch"]
        if data["head_commit"]:
            head += f" @ {data['head_commit']}"
        elif not data["has_commits"]:
            head += " (no commits yet)"
    else:
        head = f"detached @ {data['head_commit']}"
    if wt["clean"]:
        tree = "clean"
    else:
        parts = [
            f"{wt[key]} {key}"
            for key in ("staged", "unstaged", "untracked", "conflicted")
            if wt[key]
        ]
        tree = ", ".join(parts)
    rows = [
        ("Root", data["root"]),
        ("HEAD", head),
        ("Working tree", tree),
        ("Commits (HEAD)", str(data["commits_head"])),
        ("Commits (all refs)", str(data["commits_all"])),
        ("Local branches", str(data["local_branches"])),
        ("Tags", str(data["tags"])),
    ]
    if data["first_commit_date"]:
        rows.append(("First commit", data["first_commit_date"]))
        rows.append(("Last commit", data["last_commit_date"]))
    if data["shallow"]:
        rows.append(("Shallow clone", "yes"))
    if data["object_store_kib"] is not None:
        rows.append(("Object store", human_size(data["object_store_kib"] * 1024)))
    if data["remotes"]:
        rows.append(
            ("Remotes", ", ".join(f"{name} {url}" for name, url in data["remotes"].items()))
        )
    else:
        rows.append(("Remotes", "none"))
    return _kv(style, rows)


def _table(style: Style, headers: list[str], rows: list[list[str]]) -> list[str]:
    widths = [len(h) for h in headers]
    for row in rows:
        widths = [max(w, len(cell)) for w, cell in zip(widths, row, strict=True)]

    def line(cells: list[str]) -> str:
        return "  ".join(c.ljust(w) for c, w in zip(cells, widths, strict=True)).rstrip()

    return ["  " + style.dim(line(headers))] + ["  " + line(row) for row in rows]


def _short_date(iso: str | None) -> str:
    return iso[:10] if iso else "-"


def _render_history(data: dict[str, Any], style: Style) -> list[str]:
    if not data["has_commits"]:
        return ["  No commits yet."]
    lines = []
    days = data["period_days"]
    authors = data["authors_in_period"]
    rows = [
        (f"Commits, last {days} days", str(data["commits_in_period"])),
        ("Active days", str(data["active_days_in_period"])),
        ("Authors in period", str(len(authors))),
        ("Authors, all time", str(data["authors_total"])),
    ]
    if authors:
        top = ", ".join(f"{a['name']} ({a['commits']})" for a in authors[:5])
        if len(authors) > 5:
            top += f" and {len(authors) - 5} more"
        rows.append(("Top authors", top))
    lines.extend(_kv(style, rows))
    if data["recent"]:
        lines.append("")
        lines.append(f"  Recent commits on HEAD ({len(data['recent'])}):")
        lines.extend(
            _table(
                style,
                ["Hash", "Date", "Author", "Subject"],
                [
                    [c["short_hash"], _short_date(c["date"]), c["author"], c["subject"]]
                    for c in data["recent"]
                ],
            )
        )
    return lines


def _render_branches(data: dict[str, Any], style: Style) -> list[str]:
    if not data["branches"]:
        return ["  No local branches yet."]
    rows = []
    for b in data["branches"]:
        if b["upstream"] is None:
            tracking = "no upstream"
        elif b["upstream_gone"]:
            tracking = f"{b['upstream']} (gone)"
        else:
            state = []
            if b["ahead"]:
                state.append(f"ahead {b['ahead']}")
            if b["behind"]:
                state.append(f"behind {b['behind']}")
            tracking = b["upstream"] + (f" ({', '.join(state)})" if state else " (in sync)")
        rows.append(
            [
                ("* " if b["current"] else "  ") + b["name"],
                b["commit"],
                _short_date(b["last_commit_date"]),
                tracking,
            ]
        )
    lines = [f"  {data['count']} local, {data['without_upstream']} without upstream"]
    lines.extend(_table(style, ["  Branch", "Commit", "Last commit", "Upstream"], rows))
    return lines


def _render_large_files(data: dict[str, Any], style: Style) -> list[str]:
    rows = [
        ("Tracked files", str(data["tracked_files"])),
        ("Total size", human_size(data["total_size"])),
        ("Threshold", human_size(data["threshold"])),
        ("Over threshold", str(len(data["over_threshold"]))),
    ]
    if data["missing_files"]:
        rows.append(("Missing on disk", str(data["missing_files"])))
    if data["skipped_submodules"]:
        rows.append(("Submodules skipped", str(data["skipped_submodules"])))
    lines = _kv(style, rows)
    if data["largest"]:
        lines.append("")
        lines.append(f"  Largest tracked files ({len(data['largest'])}):")
        lines.extend(
            _table(
                style,
                ["Size", "Path"],
                [
                    [
                        human_size(f["size"]),
                        f["path"] + (" (missing on disk)" if f["missing"] else ""),
                    ]
                    for f in data["largest"]
                ],
            )
        )
    return lines


def _render_gitignore(data: dict[str, Any], style: Style) -> list[str]:
    if data["root_gitignore"]:
        state = "present" + ("" if data["root_gitignore_tracked"] else " (not committed)")
    else:
        state = "missing"
    rows = [
        ("Root .gitignore", state),
        ("Tracked .gitignore files", str(data["gitignore_files"])),
        ("Detected ecosystems", ", ".join(data["ecosystems"]) or "none"),
    ]
    lines = _kv(style, rows)
    if data["checks"]:
        lines.append("")
        lines.extend(
            _table(
                style,
                ["Rule", "Status", "Because of"],
                [[c["pattern"], c["status"], c["manifest"]] for c in data["checks"]],
            )
        )
    return lines


RENDERERS: dict[str, tuple[str, Callable[[dict[str, Any], Style], list[str]]]] = {
    "overview": ("Repository overview", _render_overview),
    "history": ("Commit history", _render_history),
    "branches": ("Branches", _render_branches),
    "large_files": ("Large files", _render_large_files),
    "gitignore": (".gitignore checks", _render_gitignore),
}


def _render_findings(report: Report, style: Style) -> list[str]:
    lines = [style.bold("Findings")]
    if not report.findings:
        lines.append("  No findings.")
        return lines
    for finding in report.sorted_findings():
        lines.append(f"  [{style.severity(finding.severity)}] {finding.message}")
        lines.append(f"      {style.dim('why:')} {finding.reason}")
        lines.append(f"      {style.dim('fix:')} {finding.recommendation}")
    return lines


def _render_summary(report: Report, style: Style) -> str:
    counts = report.counts()
    # "info" stays uncountable ("3 info"); "warning" takes a plural.
    parts = [
        f"{counts[s]} {s}{'s' if s == WARNING and counts[s] != 1 else ''}"
        for s in reversed(SEVERITIES)
    ]
    return style.bold("Summary: ") + ", ".join(parts)


def render_text(report: Report, color: bool = False, quiet: bool = False) -> str:
    style = Style(color)
    lines: list[str] = []
    if not quiet:
        for name, data in report.sections.items():
            title, renderer = RENDERERS[name]
            lines.append(style.bold(title))
            lines.extend(renderer(data, style))
            lines.append("")
    lines.extend(_render_findings(report, style))
    lines.append("")
    lines.append(_render_summary(report, style))
    return "\n".join(lines) + "\n"
