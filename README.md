# 🔍 Git Repo Analyzer

[![CI](https://github.com/Iqbolshoh/git-repo-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/Iqbolshoh/git-repo-analyzer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

A small, **read-only** command-line tool that looks at a Git repository and prints a clear health report: overview, commit history, branches, large files and `.gitignore` checks. Every finding says **what** was found, **why** it matters and **how** to fix it. There is no made-up health score.

- 🐍 Pure Python 3 standard library, **zero runtime dependencies**
- 🔒 Never modifies the analyzed repository and never touches the network
- 🖥 Text output for people, `--format json` for scripts and CI
- 🚦 Documented exit codes and `--fail-on` for CI gates
- ✅ Tested on Linux, macOS and Windows (GitHub Actions)

## 📑 Table of Contents

- [Installation](#-installation)
- [Quick Start](#-quick-start)
- [Screenshots](#-screenshots)
- [What It Checks](#-what-it-checks)
- [Options](#-options)
- [JSON Output](#-json-output)
- [Exit Codes](#-exit-codes)
- [Using It in CI](#-using-it-in-ci)
- [Safety: Read-Only by Design](#-safety-read-only-by-design)
- [Development](#-development)
- [Project Structure](#-project-structure)
- [Contributing](#-contributing)
- [License](#-license)
- [Connect with Me](#-connect-with-me)

## 📦 Installation

Requirements: **Python 3.10+** and **Git** on your `PATH`.

```bash
git clone https://github.com/Iqbolshoh/git-repo-analyzer.git
cd git-repo-analyzer
python3 -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install .
git-repo-analyzer --version
```

You can also run it straight from a clone without installing:

```bash
PYTHONPATH=src python3 -m git_repo_analyzer /path/to/repo
```

## 🚀 Quick Start

```bash
git-repo-analyzer                 # analyze the repository in the current directory
git-repo-analyzer ~/code/my-app   # analyze another repository (any subdirectory works too)
```

Below is a real run against a small demo repository (a Node.js project with a committed `.env`, a 6.5 MiB video, an unstaged edit and a local feature branch):

```text
$ git-repo-analyzer
Repository overview
  Root                /var/tmp/repo-git-repo-analyzer/shop-api
  HEAD                main @ 1e5b095
  Working tree        1 unstaged
  Commits (HEAD)      3
  Commits (all refs)  4
  Local branches      2
  Tags                0
  First commit        2026-12-20T10:00:00+05:00
  Last commit         2026-12-28T16:45:00+05:00
  Object store        6.6 MiB
  Remotes             none

Commit history
  Commits, last 30 days  3
  Active days            3
  Authors in period      2
  Authors, all time      2
  Top authors            Ann Lee (2), Bob Stone (1)

  Recent commits on HEAD (3):
  Hash     Date        Author     Subject
  1e5b095  2026-12-28  Ann Lee    Add product demo video
  f2ddbaa  2026-12-22  Bob Stone  Add configuration
  4cd035c  2026-12-20  Ann Lee    Initial commit

Branches
  2 local, 2 without upstream
    Branch        Commit   Last commit  Upstream
    feature/cart  75ba0d5  2026-12-30   no upstream
  * main          1e5b095  2026-12-28   no upstream

Large files
  Tracked files   5
  Total size      6.5 MiB
  Threshold       5.0 MiB
  Over threshold  1

  Largest tracked files (5):
  Size     Path
  6.5 MiB  assets/demo-video.mp4
  43 B     package.json
  22 B     .env
  18 B     src/index.js
  12 B     .gitignore

.gitignore checks
  Root .gitignore           present
  Tracked .gitignore files  1
  Detected ecosystems       Node.js

  Rule           Status       Because of
  node_modules/  not-ignored  package.json
  .env           not-ignored  .env

Findings
  [WARNING] 1 tracked file(s) are 5.0 MiB or larger: assets/demo-video.mp4 (6.5 MiB).
      why: Every version of a large file stays in history forever, making clones, fetches and CI slower.
      fix: Move binaries to Git LFS or release assets, or stop tracking generated files. Change the limit with --threshold.
  [WARNING] node_modules/ is not ignored (Node.js detected from package.json).
      why: Installed npm packages are reproducible from package.json and the lock file.
      fix: Add the line node_modules/ to .gitignore.
  [WARNING] .env is not ignored (Environment files detected from .env).
      why: A local .env file usually holds secrets such as passwords and API keys.
      fix: Add the line .env to .gitignore.
  [WARNING] 1 environment file(s) are committed: .env.
      why: Environment files usually hold passwords and API keys; once committed they stay in history even after deletion.
      fix: Remove them from the index with git rm --cached <path> and add an ignore rule. Rotate any secret that was committed.
  [INFO] Working tree has uncommitted changes: 1 unstaged.
      why: Uncommitted work is not in history and not backed up by any remote.
      fix: Commit, stash or discard the changes when you are done.
  [INFO] 2 local branch(es) have no upstream: feature/cart, main.
      why: Commits on these branches exist only in this clone unless pushed elsewhere. This is normal for local work; it does not mean the branch is stale.
      fix: Push branches you want to keep (git push -u <remote> <branch>).

Summary: 4 warnings, 2 info
```

Only want the problems? `--quiet` prints just the findings and the summary. Combined with `--fail-on warning` the same repository exits with status `1`:

```text
$ git-repo-analyzer --quiet --fail-on warning
Findings
  [WARNING] 1 tracked file(s) are 5.0 MiB or larger: assets/demo-video.mp4 (6.5 MiB).
      why: Every version of a large file stays in history forever, making clones, fetches and CI slower.
      fix: Move binaries to Git LFS or release assets, or stop tracking generated files. Change the limit with --threshold.
  [WARNING] node_modules/ is not ignored (Node.js detected from package.json).
      why: Installed npm packages are reproducible from package.json and the lock file.
      fix: Add the line node_modules/ to .gitignore.
  [WARNING] .env is not ignored (Environment files detected from .env).
      why: A local .env file usually holds secrets such as passwords and API keys.
      fix: Add the line .env to .gitignore.
  [WARNING] 1 environment file(s) are committed: .env.
      why: Environment files usually hold passwords and API keys; once committed they stay in history even after deletion.
      fix: Remove them from the index with git rm --cached <path> and add an ignore rule. Rotate any secret that was committed.
  [INFO] Working tree has uncommitted changes: 1 unstaged.
      why: Uncommitted work is not in history and not backed up by any remote.
      fix: Commit, stash or discard the changes when you are done.
  [INFO] 2 local branch(es) have no upstream: feature/cart, main.
      why: Commits on these branches exist only in this clone unless pushed elsewhere. This is normal for local work; it does not mean the branch is stale.
      fix: Push branches you want to keep (git push -u <remote> <branch>).

Summary: 4 warnings, 2 info
$ echo $?
1
```

## 📸 Screenshots

Real output of `git-repo-analyzer` v0.1.0 (installed with `pip install .`) run inside a clone of the public [javascript-xo-game](https://github.com/Iqbolshoh/javascript-xo-game) repository, with `--color always`, rendered in a terminal-style page.

**Text report**

![Text report with colors](docs/screenshots/text-report.webp)

**Quiet mode with a CI gate, and JSON output**

![Quiet mode, --fail-on exit code and JSON output](docs/screenshots/quiet-and-json.webp)

## 🧪 What It Checks

| Section | What is reported | Findings (severity) |
| --- | --- | --- |
| **Overview** | root, HEAD branch/commit, working tree (staged / unstaged / untracked / conflicted), commits on HEAD and on all refs, local branches, tags, first/last commit date, object store size, remotes | `no-commits` (info), `detached-head` (info), `shallow-clone` (info), `merge-conflicts` (warning), `uncommitted-changes` (info) |
| **History** | last `--commits` commits on HEAD (short hash, date, author, subject); for the last `--days` days: commits, active days, authors with counts; all-time author count | `no-recent-activity` (info) |
| **Branches** | every local branch with current marker, commit, last commit date, upstream and ahead/behind/gone state | `branch-no-upstream` (info, never called "stale"), `upstream-gone` (info), `current-branch-behind` (info) |
| **Large files** | tracked file count and total size, the `--top` largest files, files at or over `--threshold` (default 5 MiB) | `large-files` (warning), `github-file-size-limit` (warning, over 100 MiB) |
| **.gitignore** | root `.gitignore` present and committed, number of `.gitignore` files, detected ecosystems and whether their usual rule is in place | `no-gitignore` (warning), `gitignore-not-committed` (info), `missing-ignore-rule` (warning, or info when the rule is only in `.git/info/exclude`), `tracked-env-file` / `tracked-dependencies` / `tracked-bytecode` (warning), `tracked-os-files` (info) |

How the numbers are computed:

- **Commits** — `git rev-list --count HEAD` (commits reachable from HEAD, merges included) and `git rev-list --count --all`. Shallow clones are flagged because their counts are partial.
- **Activity period** — commits on HEAD whose *author* date falls in the last `--days` days. Authors are shown by name only, never by e-mail.
- **Branch tracking** — ahead/behind/gone come from your local refs, so they are as fresh as your last `git fetch`. The tool never fetches.
- **File sizes** — the size of each blob in the index (`git ls-files --stage` + `git cat-file --batch-check`). Staged files count, untracked files do not, files deleted on disk are still measured and marked *missing on disk*, submodule entries are skipped, and Git LFS pointer files count as the small pointers they are.
- **Ignore rules** — ecosystems are detected from tracked manifests (`package.json` → `node_modules/`, `pyproject.toml` / `setup.py` / `setup.cfg` / `requirements.txt` / `Pipfile` → `__pycache__/`, `composer.json` → `vendor/`, `Cargo.toml` and `pom.xml` → `target/`, `build.gradle(.kts)` → `build/` and `.gradle/`), also in subdirectories. `.env` is checked only when the repository has an env template (`.env.example`, `.env.sample`, …) or a `.env` file. Each rule is evaluated by `git check-ignore` itself, so nested `.gitignore` files, globs and `!` negations behave exactly as in Git. Your global excludes file is switched off for this check, because collaborators do not have it.

## ⚙️ Options

```text
$ git-repo-analyzer --help
usage: git-repo-analyzer [-h] [-V] [-f {text,json}] [-q]
                         [--color {auto,always,never}] [-n N] [--days N]
                         [--threshold SIZE] [--top N]
                         [--fail-on {never,info,warning}]
                         [path]

Analyze a Git repository (read-only) and print a health report: overview,
history, branches, large files and .gitignore checks.

positional arguments:
  path                  repository path (default: current directory)

options:
  -h, --help            show this help message and exit
  -V, --version         show program's version number and exit
  -f, --format {text,json}
                        output format
  -q, --quiet           text format: print only findings and summary
  --color {auto,always,never}
                        color text output (auto: only on a terminal and when
                        NO_COLOR is unset)
  -n, --commits N       recent commits to list (default: 10)
  --days N              activity summary period in days (default: 30)
  --threshold SIZE      large-file threshold, binary units: 500K, 5M, 1.5MiB,
                        bytes (default: 5.0 MiB)
  --top N               largest tracked files to list (default: 10)
  --fail-on {never,info,warning}
                        exit with status 1 when a finding of this severity or
                        higher exists

exit codes: 0 ok, 1 findings at or above --fail-on, 2 usage error, 3 not a Git
repository, 4 git not installed, 5 git command failed
```

Sizes use binary units: `500K` = 500 × 1024 bytes, `5M`, `1.5MiB`, `2G`, or a plain number of bytes.

## 🧾 JSON Output

`--format json` prints one object with the same data as the text report:

```json
{
  "tool": { "name": "git-repo-analyzer", "version": "0.1.0" },
  "sections": {
    "overview": { ... },
    "history": { ... },
    "branches": { ... },
    "large_files": { ... },
    "gitignore": { ... }
  },
  "summary": { "counts": { "info": 2, "warning": 4 }, "total": 6 },
  "findings": [
    {
      "code": "large-files",
      "severity": "warning",
      "section": "large_files",
      "message": "1 tracked file(s) are 5.0 MiB or larger: assets/demo-video.mp4 (6.5 MiB).",
      "reason": "Every version of a large file stays in history forever, making clones, fetches and CI slower.",
      "recommendation": "Move binaries to Git LFS or release assets, or stop tracking generated files. Change the limit with --threshold."
    }
  ]
}
```

(`summary` and the first finding are copied from the demo run above; section bodies are shortened to `...` here.) Findings are sorted warnings first. Each `code` is stable, so scripts can filter on it.

## 🚦 Exit Codes

| Code | Meaning |
| :---: | --- |
| `0` | Report printed (and no finding reached `--fail-on`) |
| `1` | Report printed and at least one finding is at or above `--fail-on` |
| `2` | Invalid command-line arguments |
| `3` | Path does not exist, is not a directory, or is not inside a Git work tree (bare repositories included) |
| `4` | `git` is not installed or not on `PATH` |
| `5` | A Git command failed unexpectedly (the error from Git is printed) |

Errors go to stderr, for example:

```text
$ git-repo-analyzer /tmp
git-repo-analyzer: error: not a Git repository (or any parent): /tmp
$ echo $?
3
```

## 🤖 Using It in CI

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0               # full history, otherwise counts are partial
- uses: actions/setup-python@v5
  with:
    python-version: "3.13"
- run: pip install git+https://github.com/Iqbolshoh/git-repo-analyzer.git
- run: git-repo-analyzer --quiet --fail-on warning
```

## 🔒 Safety: Read-Only by Design

- Git is run through `subprocess` with an argument list, never through a shell.
- `GIT_OPTIONAL_LOCKS=0` stops `git status` from refreshing `.git/index`. A test takes a snapshot of every file under `.git` (size and modification time), runs the tool in text and JSON mode, and checks that nothing changed.
- `-c core.fsmonitor=false` stops a repository's own config from running a program during `git status`; the pager and terminal prompts are disabled too.
- No command contacts a remote. `.gitignore` is never edited.
- Credentials inside remote URLs (`https://user:token@host/...`) are printed as `https://***@host/...`.

## 🛠 Development

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e . ruff
python -m unittest discover -s tests -t . -v   # 73 tests, each in throwaway repos under a temp dir
ruff check . && ruff format --check .
```

The tests build real repositories with `git init`, commits with fixed dates, branches, clones with upstreams, shallow clones, merge conflicts, submodule entries, unusual file names and large files. They ignore your own Git config (`GIT_CONFIG_GLOBAL` is set to the null device). CI runs lint plus the tests on Ubuntu with Python 3.10–3.14 and on macOS and Windows with Python 3.14.

## 🗂 Project Structure

```
git-repo-analyzer/
├── src/git_repo_analyzer/
│   ├── cli.py              # argparse entry point, options, exit codes
│   ├── gitcmd.py           # read-only Git runner and repository validation
│   ├── overview.py         # root, HEAD, working tree, counts, remotes
│   ├── history.py          # recent commits and activity summary
│   ├── branches.py         # local branches and upstream state
│   ├── large_files.py      # tracked file sizes and threshold
│   ├── gitignore_check.py  # ecosystem ignore rules, committed junk
│   ├── findings.py         # Finding model and severity levels
│   ├── report.py           # aggregation, text and JSON rendering
│   └── sizes.py            # size parsing/formatting
├── tests/                  # unittest suite (throwaway repos)
├── .github/workflows/ci.yml
├── pyproject.toml          # package metadata, console script, Ruff config
├── plan.md                 # development plan, decision log, progress log
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
└── LICENSE
```

## 🤝 Contributing

Bug reports and ideas are welcome. Please read [CONTRIBUTING.md](./CONTRIBUTING.md) first; security issues go through [SECURITY.md](./SECURITY.md). The roadmap, decisions and progress are tracked in [`plan.md`](./plan.md).

## 📄 License

Released under the [MIT License](./LICENSE).

## 📬 Connect with Me

💬 I love meeting new people and talking about tech, business and creative ideas. You can reach me on any of these platforms:

<div align="center">

[![Website](https://img.shields.io/badge/Website-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white)](https://iqbolshoh.uz)
[![Gmail](https://img.shields.io/badge/Gmail-EA4335?style=for-the-badge&logo=gmail&logoColor=white)](mailto:iilhomjonov777@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/iqbolshoh)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://linkedin.com/in/iqbolshoh)
[![Telegram](https://img.shields.io/badge/Telegram-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/+998997799333)
[![WhatsApp](https://img.shields.io/badge/WhatsApp-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://wa.me/998997799333)
[![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://instagram.com/iqbolshoh.dev)
[![X](https://img.shields.io/badge/X-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/iqbolshoh_dev)
[![YouTube](https://img.shields.io/badge/YouTube-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@iqbolshoh_dev)

</div>
