import json
from datetime import datetime, timezone
from unittest import mock

from git_repo_analyzer import history
from git_repo_analyzer.gitcmd import open_repository
from tests.helpers import RepoTestCase

DAY = 86_400
NOW = datetime(2026, 3, 1, tzinfo=timezone.utc)
NOW_TS = int(NOW.timestamp())


class HistoryTests(RepoTestCase):
    def collect(self, **kwargs):
        kwargs.setdefault("now", NOW)
        return history.collect(open_repository(self.repo), **kwargs)

    def test_no_commits(self):
        self.init()
        hist = self.collect()
        self.assertFalse(hist.has_commits)
        self.assertEqual(hist.recent, [])
        self.assertEqual(hist.commits_in_period, 0)
        self.assertEqual(history.findings(hist), [])

    def test_recent_commits_fields_and_order(self):
        self.init()
        self.commit("first commit", date=NOW_TS - 3 * DAY)
        self.commit("second: with | odd chars", date=NOW_TS - 2 * DAY, author="Ann <a@x.io>")
        self.commit("third", date=NOW_TS - DAY)
        hist = self.collect(commits=2)
        self.assertEqual([c.subject for c in hist.recent], ["third", "second: with | odd chars"])
        second = hist.recent[1]
        self.assertEqual(second.author, "Ann")
        self.assertEqual(second.date, "2026-02-27T00:00:00+00:00")
        self.assertEqual(
            len(second.short_hash), len(self.git("rev-parse", "--short", "HEAD~1").strip())
        )
        self.assertTrue(self.git("rev-parse", "HEAD~1").startswith(second.short_hash))

    def test_commits_zero_lists_none(self):
        self.init()
        self.commit("one", date=NOW_TS - DAY)
        self.assertEqual(self.collect(commits=0).recent, [])

    def test_activity_period(self):
        self.init()
        self.commit("old", date=NOW_TS - 40 * DAY, author="Old <o@x.io>")
        self.commit("a1", date=NOW_TS - 10 * DAY, author="Ann <a@x.io>")
        self.commit("a2", date=NOW_TS - 10 * DAY + 60, author="Ann <a@x.io>")
        self.commit("b1", date=NOW_TS - 5 * DAY, author="Bob <b@x.io>")
        hist = self.collect(days=30)
        self.assertEqual(hist.commits_in_period, 3)
        self.assertEqual(hist.active_days_in_period, 2)
        self.assertEqual(
            hist.authors_in_period,
            [{"name": "Ann", "commits": 2}, {"name": "Bob", "commits": 1}],
        )
        self.assertEqual(hist.authors_total, 3)
        self.assertEqual(history.findings(hist), [])
        self.assertEqual(self.collect(days=60).commits_in_period, 4)
        self.assertEqual(self.collect(days=7).commits_in_period, 1)

    def test_no_recent_activity_finding(self):
        self.init()
        self.commit("old", date=NOW_TS - 100 * DAY)
        hist = self.collect(days=30)
        self.assertEqual(hist.commits_in_period, 0)
        found = history.findings(hist)
        self.assertEqual([f.code for f in found], ["no-recent-activity"])
        self.assertEqual(found[0].severity, "info")
        self.assertIn("30 days", found[0].message)

    def test_only_head_history_counts(self):
        self.init()
        self.commit("main", date=NOW_TS - 2 * DAY)
        self.git("switch", "-q", "-c", "side")
        self.commit("side only", date=NOW_TS - DAY)
        self.git("switch", "-q", "main")
        hist = self.collect()
        self.assertEqual([c.subject for c in hist.recent], ["main"])
        self.assertEqual(hist.commits_in_period, 1)

    def test_cli_options(self):
        self.init()
        for i in range(4):
            self.commit(f"c{i}")
        code, out, _ = self.run_cli(
            str(self.repo), "-f", "json", "--commits", "2", "--days", "3650"
        )
        self.assertEqual(code, 0)
        data = json.loads(out)["sections"]["history"]
        self.assertEqual(len(data["recent"]), 2)
        self.assertEqual(data["period_days"], 3650)
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            self.run_cli(str(self.repo), "--days", "0")
