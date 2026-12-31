"""Concurrent handoffs. No git, model or network required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from brain_handoff import LIMIT, compare, html_report, text_report

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples/shift-start.md"
LEFT = ROOT / "examples/shift-warehouse.md"
RIGHT = ROOT / "examples/shift-office.md"


class ParallelHandoff(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def note(self, name, lines):
        path = self.root / name
        path.write_bytes(("## ACTIVE THREADS\n" + lines).encode())
        return path

    def edits(self, base, left, right):
        return compare(self.note("a.md", left), self.note("base.md", base),
                       parallel=self.note("b.md", right))

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "brain.py"), "handoff", *map(str, args)],
            cwd=self.root, capture_output=True, encoding="utf-8", timeout=10,
        )

    def test_two_individually_clean_copies_disagree(self):
        for note in (LEFT, RIGHT):
            pair = compare(note, BASE)
            self.assertEqual((pair["version"], pair["review_count"]), (1, 0))
            self.assertNotIn("parallel", pair)
            self.assertTrue(all("parallel" not in row for row in pair["rows"]))
        data = compare(LEFT, BASE, parallel=RIGHT)
        self.assertEqual((data["version"], data["review_count"]), (2, 1))
        self.assertEqual({r["ticket"]: r["change"] for r in data["rows"]}, {
            "WH-85": "conflict", "WH-72": "agreed", "WH-91": "parallel_only",
            "WH-98": "parallel_only", "#418": "unchanged",
        })
        issue = data["rows"][0]
        self.assertTrue(issue["review"])
        self.assertEqual([issue[side][0]["status"] for side in ("previous", "current", "parallel")],
                         ["pending", "done", "blocked"])
        self.assertIn("parallel L5 (blocked) WH-85", text_report(data))
        result = self.cli("--brain", LEFT, "--since", BASE, "--parallel", RIGHT,
                          "--check", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout), data)

    def test_switching_owners_preserves_conflicts(self):
        rows = compare(RIGHT, BASE, parallel=LEFT)["rows"]
        self.assertEqual([r["ticket"] for r in rows if r["review"]], ["WH-85"])
        self.assertEqual([r["ticket"] for r in rows if r["change"] == "current_only"],
                         ["WH-91", "WH-98"])

    def test_new_ids_and_text_only_edits(self):
        entries = self.edits("- (pending) A-1 Go",
                             "- (pending) A-1 Left\n- (ok) A-2 Same\n- (ok) A-3 X",
                             "- (pending) A-1 Right\n- (ok) A-3 Y\n- (ok) A-2 Same")
        self.assertEqual({r["ticket"]: r["change"] for r in entries["rows"]},
                         {"A-1": "conflict", "A-2": "agreed", "A-3": "conflict"})

    def test_line_numbers_and_comments_do_not_change_an_entry(self):
        before = "- (pending) A-1 Go"
        data = self.edits(before, "\n" + before + " <!-- hidden -->", before)
        row = data["rows"][0]
        self.assertEqual((row["change"], row["current"][0]["line"]), ("unchanged", 3))
        self.assertNotIn("hidden", json.dumps(row))
        self.assertEqual(self.cli("--brain", "a.md", "--since", "base.md",
                                  "--parallel", "b.md", "--check").returncode, 0)

    def test_cannot_infer_closure_from_omission(self):
        before = "- (open) A-1 Go"
        for left, right in [("", before), ("", ""), ("- (done) A-1 Go", "")]:
            with self.subTest(left=left, right=right):
                data = self.edits(before, left, right)
                self.assertEqual((data["rows"][0]["change"], data["review_count"]), ("dropped", 1))
                self.assertIn("(no entry)", text_report(data))

    def test_duplicate_on_any_side_keeps_all_lines(self):
        note = "- (ready) #7 Print\n"
        for i, side in enumerate(("previous", "current", "parallel")):
            notes = [note] * 3
            notes[i] += note
            data = self.edits(*notes)
            issue = data["rows"][0]
            self.assertEqual((issue["change"], data["review_count"]), ("duplicate", 1))
            self.assertEqual([r["line"] for r in issue[side]], [2, 3])

    def test_identical_unidentified_lines_are_never_merged(self):
        data = self.edits(*(["- (ok) Print\n- A-1 No status"] * 3))
        self.assertEqual(data["review_count"], 4)
        self.assertEqual(sorted(row["change"] for row in data["rows"]), ["unmatched"]*3 + ["unparsed"])

    def test_html_escapes_all_sources_and_preserves_provenance(self):
        data = self.edits("- (held) A-1 <link>", "- (yes) A-1 Run", "- (no) A-1 <script>stop()")
        html = html_report(data)
        self.assertIn("Parallel · L2", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script", html)
        self.assertNotIn(str(self.root), html)

    def test_require_a_base_and_distinct_edits(self):
        for args in [("--brain", LEFT, "--parallel", RIGHT),
                     ("--brain", LEFT, "--since", BASE, "--parallel", LEFT)]:
            result = self.cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--parallel", result.stderr)
        self.assertFalse(list(self.root.iterdir()))

    def test_empty_and_oversized_inputs(self):
        self.edits("", "", "")
        args = ("--brain", "a.md", "--since", "base.md", "--parallel", "b.md", "--check")
        self.assertEqual(self.cli(*args).returncode, 1)
        self.note("b.md", "x" * LIMIT)
        self.assertEqual(self.cli(*args).returncode, 2)

    def test_output_never_replaces_a_note(self):
        peer = self.note("b.md", "- (ok) A-1 Go")
        before = peer.read_bytes()
        result = self.cli("--brain", LEFT, "--since", BASE, "--parallel", peer, "--out", peer)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(peer.read_bytes(), before)
