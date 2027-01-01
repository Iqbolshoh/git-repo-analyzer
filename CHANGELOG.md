# Changelog

All notable changes to this project are documented here. The project follows [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2027-01-01

First release.

### Added

- `git-repo-analyzer` command (Python 3.10+, standard library only) with a path argument that defaults to the current directory.
- Repository overview: root, HEAD, working-tree status, commit counts (HEAD and all refs), local branches, tags, first/last commit dates, object store size, remotes with credentials redacted.
- Commit history: recent commits (`--commits`) and an activity summary for a period (`--days`).
- Branch analysis: current branch, upstream, ahead/behind, deleted upstreams, branches without upstream.
- Large file detection with a configurable threshold (`--threshold`, default 5 MiB) and list size (`--top`), plus a warning above GitHub's 100 MiB limit.
- `.gitignore` checks for Node.js, Python, Composer, Cargo, Maven, Gradle and `.env`, evaluated with `git check-ignore`; committed `.env`, `node_modules/`, bytecode and OS metadata files are reported.
- Health report with `info` / `warning` findings (what, why, fix), text and JSON output (`--format`), `--quiet`, `--color`, `--fail-on` and exit codes 0–5.
- unittest suite with throwaway repositories, Ruff configuration and GitHub Actions CI on Linux, macOS and Windows.

[0.1.0]: https://github.com/Iqbolshoh/git-repo-analyzer/releases/tag/v0.1.0
