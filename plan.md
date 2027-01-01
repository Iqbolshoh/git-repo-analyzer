# Development Plan — Git Repo Analyzer

This document is the project's working plan and progress tracker. Update it as tasks are completed, decisions change, or scope is revised.

## Project Objective

Build a lightweight, safe, cross-platform CLI that analyzes a Git repository and produces a clear, actionable repository health report.

## Working Rules

- [x] Keep this plan current; check off only work that is actually completed.
- [x] Add notable decisions and scope changes to the **Decision Log**.
- [x] Record completed work in the **Progress Log**.
- [x] Do not mark a task complete until it is implemented and, where relevant, tested.
- [x] Keep the tool read-only by default. No target-repository modifications without explicit future opt-in.
- [x] Prefer small, focused commits.

## Phase 0 — Project Setup

- [x] Choose implementation language and CLI framework
- [x] Define supported operating systems and minimum runtime versions
- [x] Set up project structure
- [x] Add package/dependency configuration
- [x] Configure formatting and linting
- [x] Configure test framework
- [x] Add CI workflow
- [x] Add initial license
- [x] Add contribution and security guidance (as scope warrants)

## Phase 1 — CLI Foundation

- [x] Implement CLI entry point
- [x] Add help and version output
- [x] Accept a target repository path (default: current directory)
- [x] Validate that the target path exists
- [x] Validate that the path is a Git repository
- [x] Handle Git-not-installed and Git-command-failure cases gracefully
- [x] Establish consistent output formatting
- [x] Add tests for CLI and error cases

## Phase 2 — Repository Overview

- [x] Detect repository root
- [x] Identify current branch
- [x] Report working-tree status
- [x] Count local branches
- [x] Count commits (document the exact counting method)
- [x] Report repository metadata available through Git
- [x] Add unit/integration tests

## Phase 3 — Commit History Analysis

- [x] Show recent commit list
- [x] Show commit hash (short form)
- [x] Show subject
- [x] Show author and date
- [x] Provide activity summary for a configurable/default period
- [x] Handle repositories with no commits
- [x] Add tests for history output and edge cases

## Phase 4 — Branch Analysis

- [x] List local branches
- [x] Mark the current branch
- [x] Show upstream/tracking branch if available
- [x] Detect branches with no upstream (report only; don't assume they're stale)
- [x] Add tests

## Phase 5 — Large File Detection

- [x] Scan tracked files
- [x] Report file sizes
- [x] Define default large-file threshold
- [x] Allow threshold customization
- [x] Exclude Git internals from scanning
- [x] Handle missing files and unusual paths safely
- [x] Add tests

## Phase 6 — `.gitignore` Checks

- [x] Check for `.gitignore`
- [x] Check common ignore-rule omissions (tailor checks to detected ecosystem when possible)
- [x] Avoid false positives and explain each warning
- [x] Do not edit `.gitignore` automatically
- [x] Add tests

## Phase 7 — Health Report

- [x] Define report sections and severity levels
- [x] Aggregate findings from completed analyzers
- [x] Provide concise summary and actionable recommendations
- [x] Avoid arbitrary/unexplained health scores
- [x] Add terminal report
- [x] Add tests for report aggregation

## Phase 8 — User Experience

- [x] Add sensible defaults
- [x] Improve terminal readability
- [x] Add quiet/verbose modes if justified
- [x] Add output format options (e.g., JSON) if justified
- [x] Add clear exit codes
- [x] Review error messages and edge cases

## Phase 9 — Quality and Release

- [x] Review test coverage
- [x] Run full test suite
- [x] Check lint/format
- [x] Review security and dependency footprint
- [x] Test on supported operating systems
- [x] Finalize README usage and installation instructions
- [x] Create release notes
- [x] Tag first release (versioning scheme to be decided) — SemVer, `v0.1.0` on 2027-01-01

## Current Status

**Status:** Released v0.1.0

**Current phase:** All phases (0–9) complete; next work goes to Notes / Ideas

**Last updated:** 2027-01-01

## Progress Log

Use newest entries at the top. Record what was actually done, results, and any follow-up tasks.

### 2027-01-01 — Phase 9 (docs and release prep)
- README rewritten from scratch: installation, a real run against a demo repository (text, `--quiet --fail-on warning` exit 1, JSON excerpt), what every section checks and how numbers are computed, options (`--help` output), exit codes, CI example, read-only guarantees, development.
- Verified: `pip install git+https://github.com/Iqbolshoh/git-repo-analyzer.git` in a fresh venv installs the `git-repo-analyzer` command (version 0.1.0); `pip install -e . ruff` in a fresh venv, then 73 tests OK and Ruff clean.
- Added CONTRIBUTING.md, SECURITY.md and CHANGELOG.md (release notes for 0.1.0).
- Coverage review: added tests for `--color never`, `NO_COLOR` and invalid numeric options, removed an unused helper; now 98% of statements (coverage.py). Uncovered: the `python -m` entry (run in a subprocess, tested but not measured), Git timeout, `dubious ownership` and check-ignore fatal-error branches, and a few defensive `continue`s for malformed Git output.
- Security/dependency review: zero runtime dependencies; Git runs with argument lists only, `GIT_OPTIONAL_LOCKS=0`, `core.fsmonitor=false`, no pager/prompt/network; remote URL credentials redacted.
- OS testing: CI passed on Ubuntu (Python 3.10–3.14), macOS and Windows (Python 3.14).
- Tagged `v0.1.0` on commit 6746242 and published the GitHub release with the CHANGELOG notes.

### 2027-01-01 — Phases 3–8
- History: last `--commits` (default 10) commits on HEAD with short hash, subject, author name and ISO date; activity summary for `--days` (default 30): commits, active days, authors with counts, all-time author count; empty repositories handled; `no-recent-activity` info finding.
- Branches: every local branch with current marker, commit, last commit date, upstream and ahead/behind/gone state; findings `branch-no-upstream` (info, explicitly "not stale"), `upstream-gone`, `current-branch-behind`.
- Large files: index blob sizes of all tracked files (staged included, untracked excluded), total size, top `--top` (default 10), `--threshold` (default 5 MiB, `500K`/`5M`/`1.5MiB`/bytes); missing-on-disk files still measured and marked; submodule entries skipped; `-z` parsing covers spaces, Unicode, newlines; findings `large-files` and `github-file-size-limit` (> 100 MiB).
- `.gitignore`: root file present/committed, number of tracked `.gitignore` files, ecosystem rules (Node.js, Python, Composer, Cargo, Maven, Gradle, `.env` when an env template or `.env` exists) probed with `git check-ignore`, including nested manifests; tracked `.env`, `node_modules/`, bytecode and OS metadata files reported. Nothing is ever written.
- Report: sections in fixed order, findings sorted warnings-first, each with why/fix lines, summary counts per severity, no score; JSON has the same data.
- Tests: 71 passing locally (Python 3.14.4, Git 2.53.0); statement coverage 97% measured with `coverage.py` (dev-only tool, not a dependency).

### 2027-01-01 — Phases 0–2
- Python package `git_repo_analyzer` under `src/`, `pyproject.toml` with the `git-repo-analyzer` console script, MIT license, `.gitignore`.
- CLI: path argument (default `.`), `--version`, `--help`, `--format text|json`, `--quiet`, `--color auto|always|never`, `--fail-on never|info|warning`, documented exit codes 0–5.
- Git runner: argument lists only, `GIT_OPTIONAL_LOCKS=0`, `LC_ALL=C`, `core.fsmonitor=false`, no pager/prompt; clear errors for missing path, file path, non-repository, bare repository, missing Git and failing Git commands.
- Overview analyzer: root, git dir, HEAD branch/commit, detached HEAD, shallow clone, commit counts, local branches, tags, remotes (credentials redacted), first/last commit dates, working-tree counts, object-store size; findings for no commits, detached HEAD, shallow clone, merge conflicts, uncommitted changes.
- Tests (unittest, throwaway repos in temp dirs) incl. a test proving a run leaves every file under `.git` unchanged (it fails when optional locks are re-enabled). Ruff lint/format config; GitHub Actions CI (lint + Python 3.10–3.14 on Ubuntu, 3.14 on macOS and Windows).

### 2026-11-27
- Started project planning.
- Created initial README and roadmap.
- Next: select stack and initialize project structure.

## Decision Log

Record important choices and the reason behind them. Newest entries at the top.

| Date | Decision | Reason / context |
|---|---|---|
| 2027-01-01 | Versioning: Semantic Versioning, first release `v0.1.0` (0.x while output formats may still change) | Signals that JSON field names may change before 1.0. |
| 2027-01-01 | Severity levels: `info` (context, nothing broken) and `warning` (likely problem worth fixing); no numeric score, summary = counts per level | Transparent: every finding carries what/why/fix; a score would hide the reasoning. |
| 2027-01-01 | No `--verbose`: the default text output already shows every section; `--quiet` prints only findings + summary; `--format json` carries all details | A verbose mode would add nothing the JSON does not already have. |
| 2027-01-01 | History covers commits reachable from HEAD; the period filters on author date; authors are shown by name only (no e-mail) | Matches what `git log` shows for the checked-out branch; avoids printing e-mail addresses in reports. |
| 2027-01-01 | Branch tracking state (ahead/behind/gone) is read from local refs only; the tool never fetches | No network access and no writes; the report states "as of the last fetch". |
| 2027-01-01 | Large files are measured by their index blob size (`ls-files --stage` + `cat-file --batch-check`), default threshold 5 MiB (inclusive), binary units; a separate warning above 100 MiB | Measures what is committed/staged even if deleted on disk; LFS pointers count as small; 100 MiB is GitHub's hard push limit. |
| 2027-01-01 | `.gitignore` rules are checked with `git check-ignore --no-index` on probe paths, with `core.excludesFile` switched off; a match only in `.git/info/exclude` is `info` ("local only") | Git itself evaluates every pattern (nested files, globs, negations) so there are no home-made false positives, and global/local excludes are not shared with collaborators. |
| 2027-01-01 | Ecosystem checks only run when the matching manifest is tracked (manifests inside `node_modules/` or `vendor/` are ignored); the `.env` check only when an env template or a `.env` file exists | Avoids warnings about rules a project does not need. |
| 2027-01-01 | Exit codes: 0 ok, 1 findings at/above `--fail-on` (default `never`), 2 usage error, 3 path missing / not a directory / not a Git work tree (bare repos included), 4 Git not installed, 5 Git command failed | Scripts and CI can tell "report produced" from "tool could not run". |
| 2027-01-01 | Commit counting: `git rev-list --count HEAD` (commits reachable from HEAD, merges included) and `git rev-list --count --all` (every ref); shallow clones flagged because counts are partial | Exact, reproducible method that matches what `git log` shows. |
| 2027-01-01 | Remote URLs are printed with `user:password@` replaced by `***@` | Avoid leaking tokens embedded in HTTPS remotes into reports or CI logs. |
| 2027-01-01 | Read-only enforcement: `GIT_OPTIONAL_LOCKS=0` (no index refresh by `git status`), `-c core.fsmonitor=false` (a repo's config cannot run a program), no pager, no prompts, no network commands | A report must never change, or execute code from, the analyzed repository. |
| 2027-01-01 | Output: plain text (ANSI colour only on a TTY, honours `NO_COLOR`) and JSON (`--format json`) | Readable in a terminal, machine-readable for scripts/CI. |
| 2027-01-01 | Supported: Linux, macOS, Windows; Python ≥ 3.10; Git ≥ 2.28 assumed (the tests use `git init -b`, CI uses each runner's Git) | Covers maintained Python versions and common developer machines; CI runs all three OSes. First CI run showed Python 3.9 is no longer available on the Ubuntu runner (and is end-of-life), so the minimum is 3.10. |
| 2027-01-01 | Tooling: `unittest` with throwaway repos in temp dirs, Ruff for lint + format, GitHub Actions CI | No extra test dependencies; Ruff is one fast tool for both jobs. |
| 2027-01-01 | Python 3 standard library only (`argparse` CLI, `subprocess` for Git), installable via `pyproject.toml` with a `git-repo-analyzer` entry point | Zero runtime dependencies, easy `pip install`, uses the real Git for exact semantics. |
| 2026-11-27 | Read-only analysis by default | Avoid accidentally modifying user repositories. |
| 2026-11-27 | Health report should explain findings, not use an opaque score | Make results transparent and actionable. |

## Change Log

Track meaningful project changes (not every tiny edit).

| Date | Change | Notes |
|---|---|---|
| 2027-01-01 | Release v0.1.0 | First tagged release (SemVer). |
| 2027-01-01 | README, CONTRIBUTING, SECURITY, CHANGELOG | Phase 9 documentation and release notes. |
| 2027-01-01 | History, branch, large-file and `.gitignore` analyzers + full health report | Phases 3–8 implemented and tested. |
| 2027-01-01 | CLI foundation + repository overview | Phases 0–2 implemented and tested. |
| 2026-11-27 | Project planning initiated | Initial scope, roadmap, and tracking structure established. |

## Notes / Ideas

- Keep future ideas here until they are accepted into the roadmap.
- Ideas not in 0.1.0: large blobs in *history* (not only the current index), merged-branch detection, more ecosystems (Go, .NET, Ruby), a `--sections` filter, publishing to PyPI.
- Distinguish planned features from implemented features.
- Update README feature status when implementation changes.
