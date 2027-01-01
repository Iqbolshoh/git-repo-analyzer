# Development Plan — Git Repo Analyzer

This document is the project's working plan and progress tracker. Update it as tasks are completed, decisions change, or scope is revised.

## Project Objective

Build a lightweight, safe, cross-platform CLI that analyzes a Git repository and produces a clear, actionable repository health report.

## Working Rules

- [ ] Keep this plan current; check off only work that is actually completed.
- [ ] Add notable decisions and scope changes to the **Decision Log**.
- [ ] Record completed work in the **Progress Log**.
- [ ] Do not mark a task complete until it is implemented and, where relevant, tested.
- [x] Keep the tool read-only by default. No target-repository modifications without explicit future opt-in.
- [ ] Prefer small, focused commits.

## Phase 0 — Project Setup

- [x] Choose implementation language and CLI framework
- [x] Define supported operating systems and minimum runtime versions
- [x] Set up project structure
- [x] Add package/dependency configuration
- [x] Configure formatting and linting
- [x] Configure test framework
- [x] Add CI workflow
- [x] Add initial license
- [ ] Add contribution and security guidance (as scope warrants)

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

- [ ] Show recent commit list
- [ ] Show commit hash (short form)
- [ ] Show subject
- [ ] Show author and date
- [ ] Provide activity summary for a configurable/default period
- [ ] Handle repositories with no commits
- [ ] Add tests for history output and edge cases

## Phase 4 — Branch Analysis

- [ ] List local branches
- [ ] Mark the current branch
- [ ] Show upstream/tracking branch if available
- [ ] Detect branches with no upstream (report only; don't assume they're stale)
- [ ] Add tests

## Phase 5 — Large File Detection

- [ ] Scan tracked files
- [ ] Report file sizes
- [ ] Define default large-file threshold
- [ ] Allow threshold customization
- [ ] Exclude Git internals from scanning
- [ ] Handle missing files and unusual paths safely
- [ ] Add tests

## Phase 6 — `.gitignore` Checks

- [ ] Check for `.gitignore`
- [ ] Check common ignore-rule omissions (tailor checks to detected ecosystem when possible)
- [ ] Avoid false positives and explain each warning
- [ ] Do not edit `.gitignore` automatically
- [ ] Add tests

## Phase 7 — Health Report

- [ ] Define report sections and severity levels
- [ ] Aggregate findings from completed analyzers
- [ ] Provide concise summary and actionable recommendations
- [ ] Avoid arbitrary/unexplained health scores
- [ ] Add terminal report
- [ ] Add tests for report aggregation

## Phase 8 — User Experience

- [ ] Add sensible defaults
- [ ] Improve terminal readability
- [ ] Add quiet/verbose modes if justified
- [ ] Add output format options (e.g., JSON) if justified
- [ ] Add clear exit codes
- [ ] Review error messages and edge cases

## Phase 9 — Quality and Release

- [ ] Review test coverage
- [ ] Run full test suite
- [ ] Check lint/format
- [ ] Review security and dependency footprint
- [ ] Test on supported operating systems
- [ ] Finalize README usage and installation instructions
- [ ] Create release notes
- [ ] Tag first release (versioning scheme to be decided)

## Current Status

**Status:** In development

**Current phase:** Phase 3 — Commit History Analysis

**Last updated:** 2027-01-01

## Progress Log

Use newest entries at the top. Record what was actually done, results, and any follow-up tasks.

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
| 2027-01-01 | CLI foundation + repository overview | Phases 0–2 implemented and tested. |
| 2026-11-27 | Project planning initiated | Initial scope, roadmap, and tracking structure established. |

## Notes / Ideas

- Keep future ideas here until they are accepted into the roadmap.
- Distinguish planned features from implemented features.
- Update README feature status when implementation changes.
