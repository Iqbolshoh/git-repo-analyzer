# Contributing

Thanks for taking the time to help. Small, focused pull requests are easiest to review.

## Before you start

- For anything bigger than a bug fix, open an issue first so the scope can be agreed.
- The tool must stay **read-only** on the analyzed repository and must not contact the network.
- Runtime code uses the Python standard library only. Please do not add runtime dependencies.
- Every finding needs a clear `message`, `reason` and `recommendation`. No numeric scores.

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e . ruff
```

## Checks

```bash
python -m unittest discover -s tests -t . -v
ruff check .
ruff format --check .
```

Tests create throwaway repositories in a temporary directory (see `tests/helpers.py`). Add a test for every new analyzer rule or finding, including the case where it must **not** fire.

## Pull requests

1. Create a branch from `main`.
2. Keep code, comments and commit messages in English.
3. Update `README.md` when behaviour or output changes, and `plan.md` (Progress Log / Decision Log) for notable changes.
4. Make sure CI is green.
