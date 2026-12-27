"""Exercise the entire offline path, including the exported CLI results."""
import json
import re
import unittest
from pathlib import Path
from unittest import mock

from eval import audit, compare, demo


class Evidence(unittest.TestCase):
    def test_prompt_identity_and_results(self):
        self.assertEqual(audit.raw_study("comparison")[1]["summary"]["correct"],
                         {"structured": 32, "summary": 26, "none": 23})
        rows = audit.trials()
        counts, paired = audit.breakdown(rows)
        self.assertEqual(len(rows), 160)
        self.assertEqual(len({r["id"] for r in rows}), 40)
        self.assertEqual({a: sum(c.values()) for a, c in counts.items()},
                         {"structured": 147, "summary": 147, "none": 118})
        self.assertEqual(paired, {"both": 145, "structured": 2, "summary": 2, "neither": 11})
        self.assertEqual([sum(counts[a][k] for k in ("current", "update", "unknown"))
                          for a in compare.ARMS], [93, 91, 91])

    def test_mismatched_model_rejected(self):
        data = audit.load("rotation")
        data["responses"][1]["model"] = "different"
        with mock.patch.object(audit, "load", return_value=data):
            with self.assertRaisesRegex(ValueError, "Mixed model"):
                audit.raw_study("rotation")

    def test_native_exports(self):
        for name in ("plugin-first", "plugin-interim", "skill-first", "skill-interim"):
            audit.plugin_run(name)
        self.assertEqual(audit.plugin_run("plugin-paired")[1:], ({"with": 8, "without": 7}, 10, 0))
        self.assertEqual(audit.plugin_run("skill-explicit")[1:], ({"with": 2}, 3, 2))
        self.assertEqual(audit.plugin_run("slash")[1:3], ({"with": 4}, 6))
        for name, folder in (("plugin-paired", "evals"), ("skill-explicit", "skill-smoke"),
                             ("slash", "slash-checks")):
            for case in audit.load(name)["cases"]:
                path = Path(__file__).resolve().parents[1] / folder / case["name"] / "case.yaml"
                self.assertIn(case["task"], path.read_text(encoding="utf-8"))

    def test_offline_demo(self):
        html = demo.render()
        match = re.search(r'<script type="application/json" id="data">(.*?)</script>', html)
        payload = json.loads(match.group(1))
        self.assertEqual(len(payload["rows"]), 160)
        self.assertEqual(len(payload["questions"]), 40)
        self.assertEqual(len(payload["projects"]), 8)
        self.assertNotIn("<script src=", html)
        self.assertIn("default-src 'none'", html)
        self.assertNotIn("{{HANDOFF_DATA}}", html)


if __name__ == "__main__":
    unittest.main()
