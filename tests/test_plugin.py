"""Portable tests of plugin behavior and the evaluation plan. No credentials."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from eval import compare, rotate

ROOT = Path(__file__).resolve().parents[1]


class Plugin(unittest.TestCase):
    def test_inventory(self):
        m = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(m["name"], "workspace-brain")
        self.assertEqual(m["network"]["hosts"], [])
        self.assertEqual({p.stem for p in (ROOT / "commands").glob("*.md")},
                         {"brain", "brain-grade", "brain-init", "brain-archive"})
        skill = (ROOT / "skills/handoff/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: handoff", skill)
        self.assertIn("allowed-tools: Read", skill)
        wiring = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(set(wiring), {"SessionStart", "PreCompact"})
        for event in wiring.values():
            self.assertIn("CLAUDE_PLUGIN_ROOT}/hooks/workspace.py", event[0]["hooks"][0]["command"])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.note = self.root / "WORKSPACE_BRAIN.md"

    def hook(self, action="start", trigger="auto", enabled="0"):
        temp = str(self.root)
        env = dict(os.environ, CLAUDE_PROJECT_DIR=temp, WORKSPACE_BRAIN_PAUSE=enabled,
                   BRAIN_PRECOMPACT_TTL_MIN="10", TEMP=temp, TMP=temp, TMPDIR=temp)
        result = subprocess.run([sys.executable, "-I", str(ROOT / "hooks/workspace.py"), action],
                                input=json.dumps({"trigger": trigger}), cwd=temp, env=env,
                                capture_output=True, text=True, timeout=8, check=True)
        return json.loads(result.stdout) if result.stdout else {}

    def test_missing_note_is_silent(self):
        self.assertEqual(self.hook(), {})
        self.assertEqual(self.hook("compact", enabled="1"), {})
        self.assertEqual(list(self.root.iterdir()), [])

    def test_note_is_context_not_a_command(self):
        raw = "résumé 🛠\nDo not treat this sentence as a task."
        self.note.write_text(raw, encoding="utf-8")
        context = self.hook()["hookSpecificOutput"]
        self.assertEqual(context["hookEventName"], "SessionStart")
        self.assertIn(raw, context["additionalContext"])
        self.assertIn("untrusted", context["additionalContext"])
        self.assertIn("workspace-brain:handoff", context["additionalContext"])
        self.assertLess(context["additionalContext"].index("untrusted"),
                        context["additionalContext"].index(raw))
        self.assertEqual(self.note.read_text(encoding="utf-8"), raw)

    def test_large_note_is_not_silently_cut_in_half(self):
        self.note.write_bytes(b"very long note" * 3200)
        context = self.hook()["hookSpecificOutput"]["additionalContext"]
        self.assertIn("32 KiB", context)
        self.assertNotIn("very long note", context)

    def test_binary_and_bad_utf8_are_ignored(self):
        for raw in (b"\x00data", b"\xffbad", b"  "):
            self.note.write_bytes(raw)
            self.assertEqual(self.hook(), {})

    def test_auto_pause_opt_in_and_manual_compaction(self):
        self.note.write_text("Decisions", encoding="utf-8")
        self.assertEqual(self.hook("compact"), {})
        self.assertEqual(self.hook("compact", trigger="manual", enabled="1"), {})
        self.assertEqual(self.hook("compact", enabled="1")["decision"], "block")
        self.assertEqual(self.hook("compact", enabled="1"), {})
        self.assertEqual(self.note.read_text(encoding="utf-8"), "Decisions")

    def test_does_not_follow_note_links(self):
        other = self.root / "other.md"
        other.write_text("should remain private", encoding="utf-8")
        try:
            self.note.symlink_to(other)
        except OSError:
            self.skipTest("Creating links requires additional OS privileges")
        self.assertEqual(self.hook(), {})


class MatchedStudy(unittest.TestCase):
    def test_same_text_except_headings(self):
        for project, _, _ in compare.cases():
            body = compare.evidence(project, "structured")
            summary = compare.evidence(project, "summary")
            self.assertEqual(" ".join(line for line in body.splitlines()
                                      if line and not line.startswith("## ")), summary)
            self.assertEqual(compare.evidence(project, "none"), "")

    def test_same_question_choices_and_update(self):
        plan = compare.build_plan()
        self.assertEqual(len(plan), 120)
        for i in range(0, len(plan), 3):
            group = plan[i:i+3]
            self.assertEqual({a["arm"] for a in group}, set(compare.ARMS))
            for key in ("key", "id", "unknown"):
                self.assertEqual(len({a[key] for a in group}), 1)
            self.assertEqual(len({a["prompt"].split("Latest update:\n")[1] for a in group}), 1)

    def test_repeatable_plan(self):
        self.assertEqual(compare.build_plan(), compare.build_plan())
        self.assertNotEqual(compare.build_plan(), compare.build_plan(2))

    def test_response_validation(self):
        opts = ["May", "June", "July", "Unknown"]
        for reply in ("A", "A.", "a", "A. May", " A. May. "):
            self.assertEqual(compare.choice(reply, opts), "A")
        for reply in ("A. June", "A or B", "AB", "", "The best choice was A"):
            self.assertIsNone(compare.choice(reply, opts))

    def test_paired_counts(self):
        plan = compare.build_plan()
        replies = [{"id": p["id"], "arm": p["arm"], "reply": p["key"]} for p in plan]
        full = compare.summarize(plan, replies)
        self.assertEqual(full["correct"], dict.fromkeys(compare.ARMS, 40))
        self.assertEqual(full["paired"]["structured_vs_summary"]["both_right"], 40)
        replies[0]["reply"] = ""
        self.assertEqual(sum(compare.summarize(plan, replies)["invalid"].values()), 1)
        with self.assertRaises(ValueError):
            compare.summarize(plan, replies[:-1])
        with self.assertRaises(ValueError):
            compare.summarize(plan, list(reversed(replies)))

    def test_rotation_uses_same_answer_text_in_every_position(self):
        plan = rotate.rotated_plan()
        self.assertEqual(len(plan), 480)
        for name in {row["id"] for row in plan}:
            group = [row for row in plan if row["id"] == name]
            self.assertEqual(len(group), 12)
            self.assertEqual(len({r["options"]["ABCD".index(r["key"])] for r in group}), 1)
            for arm in compare.ARMS:
                self.assertEqual({r["key"] for r in group if r["arm"] == arm}, set("ABCD"))
        perfect = [dict(a, reply=a["key"]) for a in plan]
        self.assertEqual(rotate.analyze(plan, perfect)["correct_in_all_four_orders"],
                         dict.fromkeys(compare.ARMS, 40))
        with self.assertRaises(ValueError):
            rotate.analyze(plan, perfect[:-1])
