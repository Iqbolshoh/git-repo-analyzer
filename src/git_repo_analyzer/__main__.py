"""Allow ``python -m git_repo_analyzer``."""

import sys

from git_repo_analyzer.cli import main

sys.exit(main())
