"""Aggregate analyzer results and render them as text or JSON."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from git_repo_analyzer import __version__
from git_repo_analyzer.findings import SEVERITIES, WARNING, Finding, severity_rank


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


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{num_bytes} B"  # pragma: no cover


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


RENDERERS: dict[str, tuple[str, Callable[[dict[str, Any], Style], list[str]]]] = {
    "overview": ("Repository overview", _render_overview),
}


def register(name: str, title: str, renderer: Callable[[dict[str, Any], Style], list[str]]) -> None:
    RENDERERS[name] = (title, renderer)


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
