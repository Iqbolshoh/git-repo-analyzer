import io
import json
import os
import unittest
from unittest import mock

from git_repo_analyzer import __version__
from git_repo_analyzer.cli import (
    EXIT_FINDINGS,
    EXIT_GIT_FAILED,
    EXIT_GIT_MISSING,
    EXIT_NOT_A_REPO,
    EXIT_OK,
    EXIT_USAGE,
    main,
)
from git_repo_analyzer.gitcmd import Git, GitCommandError, GitNotFoundError
from tests.helpers import RepoTestCase


class CliTests(RepoTestCase):
    def test_version(self):
        with mock.patch("sys.stdout") as fake, self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        written = "".join(call.args[0] for call in fake.write.call_args_list)
        self.assertIn(__version__, written)

    def test_help(self):
        with mock.patch("sys.stdout") as fake, self.assertRaises(SystemExit) as ctx:
            main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        written = "".join(call.args[0] for call in fake.write.call_args_list)
        self.assertIn("exit codes", written)
        self.assertIn("--format", written)

    def test_bad_option_is_usage_error(self):
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as ctx:
            main(["--format", "xml"])
        self.assertEqual(ctx.exception.code, EXIT_USAGE)

    def test_missing_path(self):
        code, out, err = self.run_cli(str(self.tmp / "nope"))
        self.assertEqual(code, EXIT_NOT_A_REPO)
        self.assertIn("does not exist", err)
        self.assertEqual(out, "")

    def test_path_is_a_file(self):
        target = self.tmp / "file.txt"
        target.write_text("x")
        code, _, err = self.run_cli(str(target))
        self.assertEqual(code, EXIT_NOT_A_REPO)
        self.assertIn("not a directory", err)

    def test_not_a_repository(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(self.tmp)}):
            code, _, err = self.run_cli(str(plain))
        self.assertEqual(code, EXIT_NOT_A_REPO)
        self.assertIn("not a Git repository", err)

    def test_bare_repository_rejected(self):
        bare = self.tmp / "bare.git"
        self.git("init", "-q", "--bare", str(bare), cwd=self.tmp)
        code, _, err = self.run_cli(str(bare))
        self.assertEqual(code, EXIT_NOT_A_REPO)
        self.assertIn("bare", err)

    def test_git_not_installed(self):
        self.init()
        with mock.patch.dict(os.environ, {"PATH": str(self.tmp / "empty-bin")}):
            code, out, err = self.run_cli(str(self.repo))
        self.assertEqual(code, EXIT_GIT_MISSING)
        self.assertIn("not found", err)
        self.assertEqual(out, "")

    def test_git_command_failure(self):
        self.init()
        with mock.patch(
            "git_repo_analyzer.cli.analyze",
            side_effect=GitCommandError(["log"], 128, "fatal: boom"),
        ):
            code, _, err = self.run_cli(str(self.repo))
        self.assertEqual(code, EXIT_GIT_FAILED)
        self.assertIn("fatal: boom", err)

    def test_subdirectory_resolves_to_root(self):
        self.init()
        self.commit("first", {"pkg/mod.txt": "a\n"})
        code, out, _ = self.run_cli(str(self.repo / "pkg"), "--format", "json")
        self.assertEqual(code, EXIT_OK)
        data = json.loads(out)
        self.assertEqual(
            os.path.realpath(data["sections"]["overview"]["root"]),
            os.path.realpath(self.repo),
        )

    def test_default_path_is_current_directory(self):
        self.init()
        self.commit("first")
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            code, out, _ = self.run_cli("--format", "json")
        finally:
            os.chdir(old)
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(json.loads(out)["sections"]["overview"]["commits_head"], 1)

    def test_text_output_plain_when_not_a_tty(self):
        self.init()
        self.commit("first")
        code, out, _ = self.run_cli(str(self.repo))
        self.assertEqual(code, EXIT_OK)
        self.assertIn("Repository overview", out)
        self.assertIn("Summary:", out)
        self.assertNotIn("\033[", out)

    def test_color_always(self):
        self.init()
        self.commit("first")
        _, out, _ = self.run_cli(str(self.repo), "--color", "always")
        self.assertIn("\033[1m", out)

    def test_color_never_and_no_color(self):
        self.init()
        self.commit("first")
        _, out, _ = self.run_cli(str(self.repo), "--color", "never")
        self.assertNotIn("\033[", out)
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            fake_tty = io.StringIO()
            fake_tty.isatty = lambda: True
            main([str(self.repo)], stdout=fake_tty)
        self.assertNotIn("\033[", fake_tty.getvalue())

    def test_invalid_numbers_are_usage_errors(self):
        for argv in (["--commits", "ten"], ["--top", "-1"], ["--days", "0"]):
            with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as ctx:
                main(argv)
            self.assertEqual(ctx.exception.code, EXIT_USAGE, argv)

    def test_quiet_prints_only_findings(self):
        self.init()
        self.commit("first")
        _, out, _ = self.run_cli(str(self.repo), "--quiet")
        self.assertNotIn("Repository overview", out)
        self.assertIn("Findings", out)
        self.assertIn("Summary:", out)

    def test_fail_on(self):
        self.init()
        self.commit("first", {".gitignore": "*.log\n"})
        self.write("untracked.txt")  # -> uncommitted-changes (info)
        self.assertEqual(self.run_cli(str(self.repo), "--fail-on", "warning")[0], EXIT_OK)
        self.assertEqual(self.run_cli(str(self.repo), "--fail-on", "info")[0], EXIT_FINDINGS)
        self.assertEqual(self.run_cli(str(self.repo))[0], EXIT_OK)

    def test_json_is_valid_and_structured(self):
        self.init()
        self.commit("first")
        code, out, _ = self.run_cli(str(self.repo), "-f", "json")
        self.assertEqual(code, EXIT_OK)
        data = json.loads(out)
        self.assertEqual(data["tool"]["version"], __version__)
        self.assertIn("overview", data["sections"])
        self.assertEqual(set(data["summary"]["counts"]), {"info", "warning"})

    def test_run_does_not_modify_repository(self):
        self.init()
        self.commit("first", {"a.txt": "a\n", "big.bin": b"\0" * 2048})
        self.git("branch", "feature")
        self.write("a.txt", "changed\n")
        self.write("new.txt")
        # Our own `git status` may refresh the index, so settle it before snapshotting.
        status_before = self.git("status", "--porcelain")
        # Rewrite a tracked file with identical content: its index stat data is now
        # stale, so a status call that is allowed to take locks would rewrite .git/index.
        self.write("big.bin", b"\0" * 2048)
        before = self.snapshot_git_dir()
        for fmt in ("text", "json"):
            self.run_cli(str(self.repo), "--format", fmt)
        self.assertEqual(self.snapshot_git_dir(), before)
        self.assertEqual(self.git("status", "--porcelain"), status_before)


class GitRunnerTests(unittest.TestCase):
    def test_missing_executable(self):
        with self.assertRaises(GitNotFoundError):
            Git(".", executable="definitely-not-a-git-binary-xyz").run("--version")

    def test_command_error_carries_stderr(self):
        with self.assertRaises(GitCommandError) as ctx:
            Git(".").run("definitely-not-a-subcommand")
        self.assertNotEqual(ctx.exception.returncode, 0)
        self.assertTrue(ctx.exception.stderr)


if __name__ == "__main__":
    unittest.main()
