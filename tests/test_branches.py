import unittest

from git_repo_analyzer import branches
from git_repo_analyzer.gitcmd import open_repository
from tests.helpers import RepoTestCase


class BranchTests(RepoTestCase):
    def collect(self, path=None):
        return branches.collect(open_repository(path or self.repo))

    def by_name(self, data):
        return {b.name: b for b in data.branches}

    def test_no_branches_before_first_commit(self):
        self.init()
        data = self.collect()
        self.assertEqual(data.branches, [])
        self.assertEqual(branches.findings(data), [])

    def test_local_branches_current_and_no_upstream(self):
        self.init()
        self.commit("one")
        self.git("branch", "feature/x")
        self.git("branch", "heads-lookalike")
        data = self.collect()
        named = self.by_name(data)
        self.assertEqual(sorted(named), ["feature/x", "heads-lookalike", "main"])
        self.assertTrue(named["main"].current)
        self.assertFalse(named["feature/x"].current)
        self.assertTrue(all(b.upstream is None for b in data.branches))
        found = branches.findings(data)
        self.assertEqual([f.code for f in found], ["branch-no-upstream"])
        self.assertEqual(found[0].severity, "info")
        self.assertIn("3 local branch(es)", found[0].message)
        self.assertIn("not mean the branch is stale", found[0].reason)

    def test_tracking_ahead_behind_and_gone(self):
        self.init()
        self.commit("one")
        self.commit("two")
        clone = self.tmp / "clone"
        self.git("clone", "-q", self.repo.as_uri(), str(clone), cwd=self.tmp)
        self.git("config", "user.name", "T", cwd=clone)
        self.git("config", "user.email", "t@example.com", cwd=clone)
        # origin gets a new commit and a branch that is later deleted
        self.commit("three")
        self.git("branch", "temp")
        self.git("fetch", "-q", "origin", cwd=clone)
        self.git("branch", "-q", "--track", "temp", "origin/temp", cwd=clone)
        self.git("commit", "-q", "--allow-empty", "-m", "local", cwd=clone)
        self.git("branch", "-D", "temp")
        self.git("fetch", "-q", "--prune", "origin", cwd=clone)
        self.git("branch", "solo", cwd=clone)

        data = self.collect(clone)
        named = self.by_name(data)
        main = named["main"]
        self.assertEqual(main.upstream, "origin/main")
        self.assertEqual((main.ahead, main.behind), (1, 1))
        self.assertTrue(named["temp"].upstream_gone)
        self.assertIsNone(named["solo"].upstream)
        codes = [f.code for f in branches.findings(data)]
        self.assertEqual(codes, ["branch-no-upstream", "upstream-gone", "current-branch-behind"])


class ParseTrackTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(branches.parse_track(""), (False, 0, 0))
        self.assertEqual(branches.parse_track("gone"), (True, 0, 0))
        self.assertEqual(branches.parse_track("ahead 3"), (False, 3, 0))
        self.assertEqual(branches.parse_track("behind 2"), (False, 0, 2))
        self.assertEqual(branches.parse_track("ahead 1, behind 4"), (False, 1, 4))
