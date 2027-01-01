from git_repo_analyzer import gitignore_check
from git_repo_analyzer.gitcmd import open_repository
from tests.helpers import RepoTestCase


class GitignoreTests(RepoTestCase):
    def collect(self):
        return gitignore_check.collect(open_repository(self.repo))

    def findings(self, data=None):
        return gitignore_check.findings(data or self.collect())

    def codes(self):
        return sorted(f.code for f in self.findings())

    def test_missing_root_gitignore(self):
        self.init()
        self.commit("one", {"README.md": "hi"})
        data = self.collect()
        self.assertFalse(data.root_gitignore)
        found = self.findings(data)
        self.assertEqual([f.code for f in found], ["no-gitignore"])
        self.assertEqual(found[0].severity, "warning")
        self.assertTrue(found[0].reason)

    def test_no_findings_for_empty_repository(self):
        self.init()
        self.assertEqual(gitignore_check.findings(self.collect(), has_files=False), [])

    def test_plain_repo_with_gitignore_has_no_findings(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "README.md": "hi"})
        data = self.collect()
        self.assertEqual(data.ecosystems, [])
        self.assertEqual(data.checks, [])
        self.assertEqual(self.findings(data), [])

    def test_uncommitted_gitignore(self):
        self.init()
        self.commit("one", {"README.md": "hi"})
        self.write(".gitignore", "*.log\n")
        self.assertEqual(self.codes(), ["gitignore-not-committed"])

    def test_node_rule_missing_then_present(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "package.json": "{}"})
        found = self.findings()
        self.assertEqual([f.code for f in found], ["missing-ignore-rule"])
        self.assertIn("node_modules/", found[0].message)
        self.assertIn("package.json", found[0].message)
        self.assertEqual(self.collect().ecosystems, ["Node.js"])
        self.commit("ignore", {".gitignore": "*.log\nnode_modules\n"})
        self.assertEqual(self.findings(), [])

    def test_rule_in_nested_gitignore_counts(self):
        self.init()
        self.commit(
            "one",
            {
                ".gitignore": "*.log\n",
                "web/package.json": "{}",
                "web/.gitignore": "/node_modules/\n",
            },
        )
        data = self.collect()
        self.assertEqual(
            [(c.pattern, c.status) for c in data.checks], [("web/node_modules/", "ignored")]
        )
        self.assertEqual(data.gitignore_files, 2)
        self.assertEqual(self.findings(data), [])

    def test_negated_rule_is_not_ignored(self):
        self.init()
        self.commit("one", {".gitignore": "__pycache__/\n!__pycache__/\n", "pyproject.toml": ""})
        statuses = [c.status for c in self.collect().checks]
        self.assertEqual(statuses, ["not-ignored"])

    def test_glob_rule_covers_python(self):
        self.init()
        self.commit("one", {".gitignore": "**/__pycache__\n", "pkg/setup.py": ""})
        self.assertEqual(self.findings(), [])

    def test_info_exclude_is_local_only(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "Cargo.toml": ""})
        with open(self.repo / ".git" / "info" / "exclude", "a", encoding="utf-8") as fh:
            fh.write("target/\n")
        found = self.findings()
        self.assertEqual([(f.code, f.severity) for f in found], [("missing-ignore-rule", "info")])
        self.assertIn("info/exclude", found[0].message)

    def test_global_excludes_file_is_not_trusted(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "composer.json": "{}"})
        global_ignore = self.tmp / "global-ignore"
        global_ignore.write_text("vendor/\n")
        self.git("config", "core.excludesFile", str(global_ignore))
        self.assertEqual(self.codes(), ["missing-ignore-rule"])

    def test_installed_package_manifests_are_not_ecosystems(self):
        self.init()
        self.commit(
            "one",
            {".gitignore": "node_modules/\n", "package.json": "{}"},
        )
        self.write("node_modules/dep/setup.py", "")
        self.git("add", "-f", "node_modules/dep/setup.py")
        data = self.collect()
        self.assertEqual(data.ecosystems, ["Node.js"])

    def test_env_rule_only_when_env_is_used(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "README.md": "x"})
        self.assertEqual(self.collect().checks, [])
        self.commit("env", {".env.example": "KEY=\n"})
        found = self.findings()
        self.assertEqual([f.code for f in found], ["missing-ignore-rule"])
        self.assertIn(".env", found[0].message)
        self.commit("ignore env", {".gitignore": "*.log\n.env\n"})
        self.assertEqual(self.findings(), [])

    def test_tracked_files_that_should_be_ignored(self):
        self.init()
        self.commit(
            "oops",
            {
                ".gitignore": "*.log\n",
                ".env": "SECRET=1\n",
                "config/.env.local": "X=1\n",
                ".env.example": "SECRET=\n",
                "app/__pycache__/m.cpython-312.pyc": b"\0",
                "node_modules/left-pad/index.js": "x",
                "docs/.DS_Store": b"\0",
            },
        )
        found = {f.code: f for f in self.findings()}
        self.assertEqual(found["tracked-env-file"].severity, "warning")
        self.assertIn("2 environment file(s)", found["tracked-env-file"].message)
        self.assertNotIn(".env.example", found["tracked-env-file"].message)
        self.assertIn("Rotate", found["tracked-env-file"].recommendation)
        self.assertEqual(found["tracked-bytecode"].severity, "warning")
        self.assertEqual(found["tracked-dependencies"].severity, "warning")
        self.assertEqual(found["tracked-os-files"].severity, "info")

    def test_does_not_edit_gitignore(self):
        self.init()
        self.commit("one", {".gitignore": "*.log\n", "package.json": "{}"})
        before = (self.repo / ".gitignore").read_bytes()
        self.run_cli(str(self.repo))
        self.assertEqual((self.repo / ".gitignore").read_bytes(), before)
