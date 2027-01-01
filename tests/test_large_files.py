import json
import os
import unittest
from unittest import mock

from git_repo_analyzer import large_files
from git_repo_analyzer.gitcmd import open_repository
from git_repo_analyzer.large_files import LargeFiles, TrackedFile
from git_repo_analyzer.sizes import human_size, parse_size
from tests.helpers import RepoTestCase

KIB = 1024
MIB = 1024 * 1024


class LargeFileTests(RepoTestCase):
    def collect(self, **kwargs):
        return large_files.collect(open_repository(self.repo), **kwargs)

    def test_empty_repository(self):
        self.init()
        data = self.collect()
        self.assertEqual(data.tracked_files, 0)
        self.assertEqual(large_files.findings(data), [])

    def test_sizes_threshold_and_order(self):
        self.init()
        self.commit(
            "files",
            {
                "small.txt": "a" * 100,
                "data/medium.bin": b"\1" * (200 * KIB),
                "assets/big.bin": b"\2" * (600 * KIB),
            },
        )
        data = self.collect(threshold=500 * KIB, top=2)
        self.assertEqual(data.tracked_files, 3)
        self.assertEqual(data.total_size, 100 + 200 * KIB + 600 * KIB)
        self.assertEqual([f.path for f in data.largest], ["assets/big.bin", "data/medium.bin"])
        self.assertEqual([f.path for f in data.over_threshold], ["assets/big.bin"])
        self.assertEqual(data.largest[0].size, 600 * KIB)
        found = large_files.findings(data)
        self.assertEqual([f.code for f in found], ["large-files"])
        self.assertEqual(found[0].severity, "warning")
        self.assertIn("assets/big.bin (600.0 KiB)", found[0].message)
        # default 5 MiB threshold: nothing reported
        self.assertEqual(large_files.findings(self.collect()), [])

    def test_threshold_is_inclusive(self):
        self.init()
        self.commit("exact", {"exact.bin": b"\0" * 1000})
        self.assertEqual(len(self.collect(threshold=1000).over_threshold), 1)
        self.assertEqual(len(self.collect(threshold=1001).over_threshold), 0)

    def test_staged_file_counts_and_untracked_does_not(self):
        self.init()
        self.commit("one", {"a.txt": "a"})
        self.write("staged.bin", b"\0" * 3000)
        self.git("add", "staged.bin")
        self.write("untracked.bin", b"\0" * 9000)
        paths = {f.path for f in self.collect(top=10).largest}
        self.assertIn("staged.bin", paths)
        self.assertNotIn("untracked.bin", paths)

    def test_missing_file_still_measured(self):
        self.init()
        self.commit("one", {"gone.bin": b"\0" * 4096, "kept.txt": "k"})
        os.remove(self.repo / "gone.bin")
        data = self.collect(threshold=4096)
        self.assertEqual(data.missing_files, 1)
        gone = next(f for f in data.largest if f.path == "gone.bin")
        self.assertTrue(gone.missing)
        self.assertEqual(gone.size, 4096)
        self.assertEqual(len(data.over_threshold), 1)

    def test_unusual_paths(self):
        self.init()
        names = ["with space.txt", "ünïcödé.txt", "-dash.txt", "semi;colon$.txt"]
        if os.name != "nt":
            names.append("new\nline.txt")
        self.commit("odd", {name: "x" * 10 for name in names})
        data = self.collect(top=20)
        self.assertEqual(sorted(f.path for f in data.largest), sorted(names))
        self.assertEqual(data.missing_files, 0)

    def test_submodule_entries_are_skipped(self):
        self.init()
        self.commit("one", {"a.txt": "a"})
        sub = self.tmp / "sub"
        self.init(sub)
        self.git("commit", "-q", "--allow-empty", "-m", "s", cwd=sub)
        head = self.git("rev-parse", "HEAD", cwd=sub).strip()
        self.git("update-index", "--add", "--cacheinfo", f"160000,{head},vendor/sub")
        data = self.collect()
        self.assertEqual(data.skipped_submodules, 1)
        self.assertEqual(data.tracked_files, 1)

    def test_github_limit_finding(self):
        data = LargeFiles(
            threshold=5 * MIB,
            over_threshold=[TrackedFile("huge.iso", 150 * MIB), TrackedFile("big.zip", 6 * MIB)],
        )
        codes = [f.code for f in large_files.findings(data)]
        self.assertEqual(codes, ["large-files", "github-file-size-limit"])

    def test_cli_threshold_and_top(self):
        self.init()
        self.commit("f", {"a.bin": b"\0" * 2048, "b.txt": "b"})
        code, out, _ = self.run_cli(str(self.repo), "-f", "json", "--threshold", "2K", "--top", "1")
        self.assertEqual(code, 0)
        data = json.loads(out)["sections"]["large_files"]
        self.assertEqual(data["threshold"], 2048)
        self.assertEqual(len(data["largest"]), 1)
        self.assertEqual(data["over_threshold"][0]["path"], "a.bin")
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as ctx:
            self.run_cli(str(self.repo), "--threshold", "lots")
        self.assertEqual(ctx.exception.code, 2)


class SizeTests(unittest.TestCase):
    def test_parse(self):
        cases = {
            "1048576": MIB,
            "500K": 500 * KIB,
            "500k": 500 * KIB,
            "5M": 5 * MIB,
            "5MB": 5 * MIB,
            "1.5MiB": int(1.5 * MIB),
            "2G": 2 * 1024 * MIB,
            " 10 KiB ": 10 * KIB,
        }
        for text, expected in cases.items():
            self.assertEqual(parse_size(text), expected, text)
        for bad in ("", "abc", "-1", "5X", "0", "1.5.5M"):
            with self.assertRaises(ValueError, msg=bad):
                parse_size(bad)

    def test_human(self):
        self.assertEqual(human_size(0), "0 B")
        self.assertEqual(human_size(1023), "1023 B")
        self.assertEqual(human_size(1536), "1.5 KiB")
        self.assertEqual(human_size(5 * MIB), "5.0 MiB")
        self.assertEqual(human_size(3 * 1024 * MIB), "3.0 GiB")
