"""Large tracked file detection.

Sizes come from the blobs recorded in the index (what ``git add`` stored), so
files deleted from the working tree are still measured and Git LFS pointer
files count as the small pointers they are in history.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from git_repo_analyzer.findings import WARNING, Finding
from git_repo_analyzer.gitcmd import Git
from git_repo_analyzer.sizes import human_size

SECTION = "large_files"
DEFAULT_THRESHOLD = 5 * 1024 * 1024  # 5 MiB
DEFAULT_TOP = 10
GITHUB_HARD_LIMIT = 100 * 1024 * 1024  # GitHub rejects pushes with files over 100 MiB

_GITLINK_MODE = "160000"  # submodule entry, not a file


@dataclass
class TrackedFile:
    path: str
    size: int
    missing: bool = False  # tracked but deleted from the working tree


@dataclass
class LargeFiles:
    threshold: int = DEFAULT_THRESHOLD
    tracked_files: int = 0
    total_size: int = 0
    missing_files: int = 0
    skipped_submodules: int = 0
    largest: list[TrackedFile] = field(default_factory=list)
    over_threshold: list[TrackedFile] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = dict(self.__dict__)
        data["largest"] = [dict(f.__dict__) for f in self.largest]
        data["over_threshold"] = [dict(f.__dict__) for f in self.over_threshold]
        return data


def _is_git_internal(path: str) -> bool:
    return ".git" in PurePosixPath(path).parts


def collect(git: Git, threshold: int = DEFAULT_THRESHOLD, top: int = DEFAULT_TOP) -> LargeFiles:
    result = LargeFiles(threshold=threshold)
    entries: dict[str, str] = {}  # path -> blob id (stage 0 or the first conflict stage)
    raw = git.run("ls-files", "-z", "--stage").stdout
    for entry in raw.split("\0"):
        if not entry:
            continue
        meta, _, path = entry.partition("\t")
        mode, blob, _stage = meta.split(" ")
        if mode == _GITLINK_MODE:
            result.skipped_submodules += 1
            continue
        if _is_git_internal(path) or path in entries:
            continue
        entries[path] = blob

    sizes: dict[str, int] = {}
    unique = sorted(set(entries.values()))
    if unique:
        batch = git.run(
            "cat-file", "--batch-check=%(objectname) %(objectsize)", input="\n".join(unique) + "\n"
        ).stdout
        for line in batch.splitlines():
            parts = line.split(" ")
            if len(parts) == 2 and parts[1].isdigit():
                sizes[parts[0]] = int(parts[1])

    root = str(git.path)
    files = []
    for path, blob in entries.items():
        size = sizes.get(blob, 0)
        missing = not os.path.lexists(os.path.join(root, *PurePosixPath(path).parts))
        files.append(TrackedFile(path, size, missing))

    result.tracked_files = len(files)
    result.total_size = sum(f.size for f in files)
    result.missing_files = sum(1 for f in files if f.missing)
    files.sort(key=lambda f: (-f.size, f.path))
    result.largest = files[: max(top, 0)]
    result.over_threshold = [f for f in files if f.size >= threshold]
    return result


def findings(data: LargeFiles) -> list[Finding]:
    result: list[Finding] = []
    if data.over_threshold:
        shown = ", ".join(f"{f.path} ({human_size(f.size)})" for f in data.over_threshold[:5])
        more = len(data.over_threshold) - min(len(data.over_threshold), 5)
        result.append(
            Finding(
                "large-files",
                WARNING,
                SECTION,
                f"{len(data.over_threshold)} tracked file(s) are {human_size(data.threshold)} or "
                f"larger: {shown}" + (f" and {more} more" if more else "") + ".",
                "Every version of a large file stays in history forever, making clones, "
                "fetches and CI slower.",
                "Move binaries to Git LFS or release assets, or stop tracking generated files. "
                "Change the limit with --threshold.",
            )
        )
    over_limit = [f for f in data.over_threshold if f.size > GITHUB_HARD_LIMIT]
    if over_limit:
        result.append(
            Finding(
                "github-file-size-limit",
                WARNING,
                SECTION,
                f"{len(over_limit)} tracked file(s) exceed 100 MiB: "
                + ", ".join(f.path for f in over_limit[:5])
                + ".",
                "GitHub rejects pushes that contain files larger than 100 MiB.",
                "Use Git LFS for these files before pushing to GitHub.",
            )
        )
    return result
