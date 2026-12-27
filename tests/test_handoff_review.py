"""Retrospective handoff annotations must stay attached to the original evidence."""
import unittest
from html import escape
from unittest import mock

from eval import audit, handoff_cases


class HandoffReview(unittest.TestCase):
    def test_separate_outcomes_on_the_same_six_handoffs(self):
        rows = handoff_cases.review_cases()
        self.assertEqual(handoff_cases.summarize(rows), {
            "without": {"cases": 6, "passed": 1, "calls": 0, "supported": 3, "format": 0},
            "with": {"cases": 6, "passed": 1, "calls": 0, "supported": 4, "format": 1},
            "direct": {"cases": 6, "passed": 5, "calls": 2, "supported": 6, "format": 4},
        })
        self.assertEqual({r["key"] for r in rows if "direct" not in r["arms"]},
                         {"control-dictionary", "control-queue"})
        self.assertEqual({r["key"] for r in rows if r["arms"].get("direct", {}).get("handoff_calls")},
                         {"decoy-signature", "same-ticket"})

    def test_correct_format_can_hide_a_wrong_answer_and_vice_versa(self):
        by_key = {row["key"]: row for row in handoff_cases.review_cases()}
        release = by_key["cancelled-release"]["review"]["arms"]["with"]
        self.assertEqual((release["conclusion"], release["format"]), ("wrong", True))
        west = by_key["scoped-change"]
        for side, recorded in west["arms"].items():
            self.assertFalse(recorded["passed"])
            review = west["review"]["arms"][side]
            self.assertEqual((review["conclusion"], review["format"]), ("supported", False))
        conflict = by_key["handover-conflict"]
        self.assertTrue(conflict["arms"]["direct"]["passed"])
        self.assertFalse(conflict["review"]["arms"]["direct"]["format"])

    def test_edit_preserving_the_recorded_score_invalidates_review(self):
        runs = {name: audit.load(name) for name in
                ("transfer-after", "transfer-direct", "transfer-review")}
        edited = next(c for c in runs["transfer-after"]["cases"] if c["name"] == "scoped-change")
        edited["arms"]["without"]["answer"] = "The region still paused is East."
        # The original single-word check still fails, but the conclusion is now wrong.
        audit.recheck_answers("transfer-after", runs["transfer-after"])
        with mock.patch.object(audit, "load", side_effect=runs.__getitem__):
            with self.assertRaisesRegex(ValueError, "Review the annotations again"):
                handoff_cases.review_cases()

    def test_fixture_and_review_coverage_are_checked(self):
        with mock.patch.object(handoff_cases, "_fixture", return_value=""):
            with self.assertRaisesRegex(ValueError, "fixtures changed"):
                handoff_cases.review_cases()
        runs = {name: audit.load(name) for name in
                ("transfer-after", "transfer-direct", "transfer-review")}
        del runs["transfer-review"]["cases"]["same-ticket"]["arms"]["without"]
        with mock.patch.object(audit, "load", side_effect=runs.__getitem__):
            with self.assertRaisesRegex(ValueError, "Review conditions changed for same-ticket"):
                handoff_cases.review_cases()

    def test_report_exposes_all_answers_and_notes_offline(self):
        html = handoff_cases.render()
        self.assertIn("Retrospective review", html)
        self.assertIn("default-src 'none'", html)
        self.assertNotIn("<script", html)
        self.assertEqual(html.count('<div class="answer">'), 22)
        for row in handoff_cases.review_cases():
            self.assertIn(escape(row["task"]), html)
            if row["note"]:
                self.assertIn(escape(row["note"]), html)
            for side, arm in row["arms"].items():
                self.assertIn(escape(arm["answer"]), html)
                self.assertIn(escape(row["review"]["arms"][side]["reason"]), html)


if __name__ == "__main__":
    unittest.main()
