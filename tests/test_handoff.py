"""The report is an extract of the source, not an inferred project history."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from brain_handoff import LIMIT, compare, html_report, snapshot, text_report

ROOT = Path(__file__).resolve().parents[1]
START = ROOT / "examples/shift-start.md"
END = ROOT / "examples/shift-end.md"


class Handoff(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.note = Path(folder.name) / "WORKSPACE_BRAIN.md"

    def put(self, lines):
        self.note.write_bytes(("## ACTIVE THREADS\n" + lines).encode())
        return self.note

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "brain.py"), "handoff", *args],
                              cwd=self.note.parent, capture_output=True, text=True,
                              encoding="utf-8", timeout=10)

    def test_commitments_with_audit_trail(self):
        data = compare(END, START)
        index = {row["ticket"]: row for row in data["rows"]}
        self.assertEqual({k: v["change"] for k, v in index.items()}, {
            "WH-72": "changed", "WH-85": "duplicate", "WH-91": "missing",
            "WH-98": "added", "#418": "unchanged"})
        self.assertEqual(data["review_count"], 2)
        self.assertTrue(all(r["review"] for r in data["rows"][:2]))
        self.assertEqual(index["WH-72"]["current"][0]["status"], "ready to test")
        self.assertEqual(index["WH-72"]["previous"][0]["status"], "blocked")
        self.assertEqual(index["WH-91"]["current"], [])
        self.assertEqual([x["line"] for x in index["WH-85"]["current"]], [5, 6])

    def test_preserves_text_changes_without_a_status_change(self):
        self.put("- (ready) #418 Ask the designer to review.")
        data = compare(self.note, START)
        self.assertEqual(next(r["change"] for r in data["rows"] if r["ticket"] == "#418"),
                         "changed")

    def test_correction_after_inline_comment_is_visible_in_each_report(self):
        before = self.put("- (pending) JOB-27 Print proof. <!-- private team A -->")
        earlier = before.rename(before.with_name("yesterday.md"))
        self.put("- (pending) JOB-27 Print proof. <!-- private team B -->")
        self.assertEqual(compare(self.note, earlier)["rows"][0]["change"], "unchanged")
        self.put("- (pending) JOB-27 Print proof. <!-- private team B --> "
                 "Correction: wait <!-- private date --> for a new proof.")
        data = compare(self.note, earlier)
        self.assertEqual(data["rows"][0]["change"], "changed")
        for report in (text_report(data), html_report(data), json.dumps(data)):
            self.assertIn("JOB-27 Print proof. Correction: wait for a new proof.", report)
            self.assertNotIn("private", report)

    def test_multiline_comments_preserve_visible_text_and_original_lines(self):
        self.put("- (held) JOB-27 Print proof. <!-- private\n"
                 "- (done) JOB-27 private example\n"
                 "--> Correction: wait for a new proof.\n"
                 "<!-- private --> <!-- private\n"
                 "- (done) JOB-29 private example\n"
                 "--> - (ready) JOB-28 Check ink. <!-- private -->\n"
                 "- (pending) JOB-30 Count stock. <!-- private\n"
                 "--> - (held) JOB-31 Review. <!-- private\n"
                 "--> ### Past work\n"
                 "- (done) JOB-32 Old example.\n")
        entries = snapshot(self.note)
        self.assertEqual([(r["ticket"], r["line"]) for r in entries],
                         [("JOB-27", 2), ("JOB-28", 7), ("JOB-30", 8), ("JOB-31", 9)])
        self.assertIn("Correction: wait for a new proof.", entries[0]["text"])
        self.assertNotIn("private", json.dumps(entries))

    def test_unclosed_comment_keeps_visible_prefix_and_hides_the_rest(self):
        self.put("- (held) JOB-1 Wait. <!-- private --> Call back. <!-- private\n"
                 "- (ready) JOB-2 private example\n")
        self.assertEqual([r["text"] for r in snapshot(self.note)], ["JOB-1 Wait. Call back."])

    def test_comments_do_not_manufacture_ticket_ids(self):
        self.put("- (ready) JOB-<!-- private -->27 Print\n"
                 "- (held) #4<!-- private -->18 Hold\n"
                 "- (pending) JOB-2<!-- private -->7 Inspect\n"
                 "- (ready) JOB-27<!-- private --> Approve\n")
        entries = snapshot(self.note)
        self.assertEqual([r["ticket"] for r in entries], [None, None, None, "JOB-27"])
        self.assertEqual(entries[1]["text"], "#4 18 Hold")

    def test_comment_markers_inside_fences_stay_inert(self):
        self.put("```md <!-- private\n- (done) JOB-10 example\n```\n"
                 "<!-- private --> ~~~md\n<!-- private\n- (held) JOB-11 example\n~~~\n"
                 "- (ready) JOB-12 Print. <!-- private --> Check ink.\n")
        self.assertEqual([r["text"] for r in snapshot(self.note)], ["JOB-12 Print. Check ink."])

    def test_unidentified_bullets_are_never_joined_by_guessing(self):
        self.put("- (blocked) Request legal sign-off\n- (done) Export reviewed\n- Wrong format")
        rows = compare(self.note, self.note)["rows"]
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["review"] for r in rows))
        self.assertTrue(all(not r["previous"] or not r["current"] for r in rows))
        self.assertIn("unparsed", [r["change"] for r in rows])

    def test_only_leading_exact_identifiers(self):
        self.put("- (ready) #44b title\n- (held) Approval for AA-2\n"
                 "- (done) D1-11: fixed\n* (paused) AB-7—stalled\n- (blocked) #1")
        self.assertEqual([i["ticket"] for i in snapshot(self.note)],
                         [None, None, "D1-11", "AB-7", "#1"])

    def test_no_markdown_example_becomes_work(self):
        self.put("<!-- examples\n- (done) X-1 secret\n-->\n````md\n```\n"
                 "- (done) X-2 sample\n````\n~~~\n- (pending) #7 sample\n~~~\n"
                 "> - (done) X-4 email\n- (ready) X-5 print\n"
                 "## DECISIONS LOG\n- (done) X-6 earlier")
        self.assertEqual([i["ticket"] for i in snapshot(self.note)], ["X-5"])

    def test_just_installed_template_has_no_real_tasks(self):
        source = ROOT / "template" / "WORKSPACE_BRAIN.md"
        self.assertEqual(snapshot(source), [])
        self.assertEqual(self.cli("--brain", str(source), "--check").returncode, 1)

    def test_legacy_placeholders_cannot_pass_as_live_work(self):
        self.put("- (pending) <Thread description> (YYYY-MM-DD)\n"
                 "- (in-progress) <Thread description> (YYYY-MM-DD)\n"
                 "- (done) <Thread description> (YYYY-MM-DD)\n")
        self.assertEqual(snapshot(self.note), [])
        self.assertEqual(self.cli("--check").returncode, 1)

    def test_nested_notes_do_not_overrule_a_ticket_or_approve_another(self):
        self.put("- (blocked) UI-9 Needs review\n  - (done) UI-9 Previous attempt\n"
                 "   - (approved) UI-2 Example\n\t- (approved) UI-3 Example\n"
                 "- (ready) UI-5 Print\n")
        rows = compare(self.note)["rows"]
        self.assertEqual([(r["ticket"], r["current"][0]["status"]) for r in rows],
                         [("UI-9", "blocked"), ("UI-5", "ready")])
        self.assertEqual(rows[1]["current"][0]["line"], 6)

    def test_subheading_ends_the_flat_list(self):
        self.put("- (pending) UI-4 Awaiting artwork\n### Examples\n- (done) UI-9 Example\n")
        self.assertEqual([r["ticket"] for r in snapshot(self.note)], ["UI-4"])

    def test_current_task_with_similar_wording_survives(self):
        self.put("- (pending) UI-10 Replace <Thread description> (YYYY-MM-DD)\n"
                 "- (done) Finish revising the template\n")
        self.assertEqual(len(snapshot(self.note)), 2)

    def test_utf8_bom_crlf_and_line_numbers(self):
        self.note.write_bytes("# Morning\r\n## Active Threads\r\n- (ready) D-24 café".encode("utf-8-sig"))
        data = compare(self.note)
        self.assertIn("current L3 (ready) D-24 café", text_report(data))
        self.assertEqual(data["review_count"], 0)

    def test_single_file_can_show_items_without_ids(self):
        self.put("- (pending) Revise layout")
        self.assertEqual(compare(self.note)["rows"][0]["change"], "current")
        self.assertEqual(self.cli("--check").returncode, 0)

    def test_html_is_local_and_contains_no_active_markup_from_notes(self):
        self.put('- (ready) #7 <img src="bad"> & tea <script>run()</script>')
        rendered = html_report(compare(self.note))
        self.assertIn("&lt;img", rendered)
        self.assertNotIn("<img", rendered)
        self.assertNotIn("<script", rendered)
        self.assertNotIn(str(self.note.parent), rendered)
        self.assertIn("default-src 'none'", rendered)

    def test_consistent_json_and_exit_status(self):
        result = self.cli("--brain", str(END), "--since", str(START), "--check", "--format", "json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), compare(END, START))
        self.assertEqual(self.cli("--brain", str(END)).returncode, 0)
        self.put("")
        self.assertEqual(self.cli("--check").returncode, 1)

    def test_does_not_replace_existing_report_or_source(self):
        self.put("- (ready) X-5 tea")
        original = self.note.read_bytes()
        self.assertEqual(self.cli("--out", str(self.note)).returncode, 2)
        self.assertEqual(self.note.read_bytes(), original)
        new = self.note.parent / "brief.html"
        self.assertEqual(self.cli("--out", str(new), "--format", "html").returncode, 0)
        self.assertIn("X-5 tea", new.read_text(encoding="utf-8"))
        self.assertEqual(self.cli("--out", str(new)).returncode, 2)

    def test_invalid_inputs_are_errors(self):
        self.assertEqual(self.cli().returncode, 2)
        for raw in [b"no section", b"## ACTIVE THREADS\n\x00data", b"\xff", b"x" * (LIMIT + 1)]:
            self.note.write_bytes(raw)
            with self.assertRaises(ValueError):
                snapshot(self.note)
