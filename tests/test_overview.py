import json
import unittest

from git_repo_analyzer import overview
from git_repo_analyzer.gitcmd import open_repository
from tests.helpers import RepoTestCase


class OverviewTests(RepoTestCase):
    def collect(self):
        return overview.collect(open_repository(self.repo))

    def codes(self, ov):
        return {f.code for f in overview.findings(ov)}

    def test_empty_repository(self):
        self.init()
        ov = self.collect()
        self.assertFalse(ov.has_commits)
        self.assertEqual(ov.head_branch, "main")
        self.assertIsNone(ov.head_commit)
        self.assertEqual(ov.commits_head, 0)
        self.assertEqual(ov.commits_all, 0)
        self.assertEqual(ov.local_branches, 0)
        self.assertTrue(ov.working_tree.clean)
        self.assertEqual(self.codes(ov), {"no-commits"})

    def test_counts_and_dates(self):
        self.init()
        self.commit("one", date=1_767_225_600)
        self.commit("two", date=1_767_312_000)
        self.git("switch", "-q", "-c", "feature")
        self.commit("three on feature", date=1_767_398_400)
        self.git("switch", "-q", "main")
        self.git("tag", "v1")
        ov = self.collect()
        self.assertEqual(ov.head_branch, "main")
        self.assertFalse(ov.detached)
        self.assertEqual(ov.commits_head, 2)
        self.assertEqual(ov.commits_all, 3)
        self.assertEqual(ov.local_branches, 2)
        self.assertEqual(ov.tags, 1)
        self.assertEqual(ov.first_commit_date, "2026-01-01T00:00:00+00:00")
        self.assertEqual(ov.last_commit_date, "2026-01-02T00:00:00+00:00")
        self.assertTrue(ov.working_tree.clean)
        self.assertFalse(ov.shallow)
        self.assertIsNotNone(ov.object_store_kib)
        self.assertEqual(self.codes(ov), set())

    def test_working_tree_status(self):
        self.init()
        self.commit("one", {"a.txt": "a\n", "b.txt": "b\n", "c.txt": "c\n"})
        self.write("a.txt", "changed\n")  # unstaged
        self.write("b.txt", "staged\n")
        self.git("add", "b.txt")
        self.git("mv", "c.txt", "renamed.txt")  # staged rename
        self.write("new1.txt")
        self.write("new2.txt")
        ov = self.collect()
        wt = ov.working_tree
        self.assertEqual((wt.staged, wt.unstaged, wt.untracked, wt.conflicted), (2, 1, 2, 0))
        self.assertIn("uncommitted-changes", self.codes(ov))

    def test_detached_head(self):
        self.init()
        self.commit("one")
        self.commit("two")
        self.git("checkout", "-q", "--detach", "HEAD~1")
        ov = self.collect()
        self.assertTrue(ov.detached)
        self.assertIsNone(ov.head_branch)
        self.assertEqual(ov.commits_head, 1)
        self.assertEqual(ov.commits_all, 2)
        self.assertIn("detached-head", self.codes(ov))

    def test_merge_conflict_is_warning(self):
        self.init()
        self.commit("base", {"f.txt": "base\n"})
        self.git("switch", "-q", "-c", "other")
        self.commit("other", {"f.txt": "other\n"})
        self.git("switch", "-q", "main")
        self.commit("main", {"f.txt": "main\n"})
        self.git("merge", "-q", "other", check=False)  # conflicts -> nonzero exit
        ov = self.collect()
        self.assertEqual(ov.working_tree.conflicted, 1)
        severities = {f.code: f.severity for f in overview.findings(ov)}
        self.assertEqual(severities["merge-conflicts"], "warning")

    def test_shallow_clone(self):
        self.init()
        for i in range(3):
            self.commit(f"c{i}")
        clone = self.tmp / "shallow"
        self.git(
            "clone",
            "-q",
            "--depth",
            "1",
            self.repo.as_uri(),
            str(clone),
            cwd=self.tmp,
        )
        ov = overview.collect(open_repository(clone))
        self.assertTrue(ov.shallow)
        self.assertEqual(ov.commits_head, 1)
        self.assertIn("shallow-clone", self.codes(ov))
        self.assertIn("origin", ov.remotes)

    def test_remote_credentials_are_redacted(self):
        self.init()
        self.commit("one")
        self.git("remote", "add", "origin", "https://user:secret-token@example.com/r.git")
        self.git("remote", "add", "ssh", "git@example.com:r.git")
        ov = self.collect()
        self.assertEqual(ov.remotes["origin"], "https://***@example.com/r.git")
        self.assertEqual(ov.remotes["ssh"], "git@example.com:r.git")
        code, out, _ = self.run_cli(str(self.repo), "-f", "json")
        self.assertNotIn("secret-token", out)
        self.assertEqual(
            json.loads(out)["sections"]["overview"]["remotes"]["origin"],
            "https://***@example.com/r.git",
        )


class ParseStatusTests(unittest.TestCase):
    def test_parse(self):
        raw = "M  a\0 M b\0MM c\0R  new\0old\0?? u\0UU x\0!! ign\0"
        wt = overview.parse_status(raw)
        self.assertEqual((wt.staged, wt.unstaged, wt.untracked, wt.conflicted), (3, 2, 1, 1))


if __name__ == "__main__":
    unittest.main()
