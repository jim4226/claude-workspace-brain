"""Smoke tests: install into a temp project and exercise the hooks and CLI.

Stdlib only. Run from the repo root:

    python -m unittest discover -s tests -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = sys.executable

INSTALLED = [
    ".claude/settings.json",
    ".claude/hooks/brain_session_start.py",
    ".claude/hooks/brain_pre_compact.py",
    ".claude/hooks/brain_stop.py",
    ".claude/commands/brain.md",
    ".claude/commands/brain-init.md",
    ".claude/commands/brain-archive.md",
    ".claude/commands/brain-grade.md",
    ".claude/scripts/brain_lint.py",
    "WORKSPACE_BRAIN.md",
]


def run(args, cwd, stdin="", env=None):
    full_env = dict(os.environ, **(env or {}))
    return subprocess.run(
        [PY] + args, cwd=str(cwd), input=stdin, text=True,
        capture_output=True, env=full_env, encoding="utf-8",
    )


class InstalledProject(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.target = Path(self._tmp.name)
        # Unique cwd per test keeps the PreCompact one-shot marker separate.
        r = run([str(REPO / "_install.py"), "--target", str(self.target), "--yes",
                 "--python", "python3"], cwd=REPO)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def tearDown(self):
        self._tmp.cleanup()

    def settings(self):
        return json.loads((self.target / ".claude/settings.json").read_text(encoding="utf-8"))

    def commands(self):
        return [h["command"] for blocks in self.settings()["hooks"].values()
                for b in blocks for h in b["hooks"]]

    def test_all_files_installed(self):
        for rel in INSTALLED:
            self.assertTrue((self.target / rel).is_file(), rel)

    def test_hook_commands_use_chosen_interpreter(self):
        cmds = self.commands()
        self.assertEqual(len(cmds), 2)
        self.assertTrue(all(c.startswith("python3 .claude/hooks/") for c in cmds), cmds)

    def test_reinstall_is_idempotent_even_with_other_interpreter(self):
        before = self.settings()
        r = run([str(REPO / "_install.py"), "--target", str(self.target), "--yes",
                 "--python", "python"], cwd=REPO)
        self.assertEqual(r.returncode, 0)
        self.assertIn("already-present", r.stdout)
        self.assertEqual(before, self.settings())

    def test_stop_hook_opt_in(self):
        r = run([str(REPO / "_install.py"), "--target", str(self.target), "--yes",
                 "--with-stop-hook", "--python", "python3"], cwd=REPO)
        self.assertEqual(r.returncode, 0)
        self.assertIn("Stop", self.settings()["hooks"])

    def test_linter_scores_template(self):
        r = run([".claude/scripts/brain_lint.py"], cwd=self.target)
        self.assertEqual(r.returncode, 0)
        # Header freshness falls back to file mtime, so don't pin the score.
        self.assertRegex(r.stdout, r"Score: \d+/100")
        self.assertIn("All 7 required sections present", r.stdout)

    def test_session_start_injects_brain(self):
        r = run([".claude/hooks/brain_session_start.py"], cwd=self.target,
                stdin='{"source":"startup"}')
        self.assertIn("WORKSPACE BRAIN (auto-loaded at SessionStart)", r.stdout)
        self.assertIn("## ACTIVE FOCUS", r.stdout)
        r = run([".claude/hooks/brain_session_start.py"], cwd=self.target,
                stdin='{"source":"compact"}')
        self.assertIn("Reconcile against it", r.stdout)

    def test_session_start_truncates_large_brain(self):
        (self.target / "WORKSPACE_BRAIN.md").write_text("x" * 4096, encoding="utf-8")
        r = run([".claude/hooks/brain_session_start.py"], cwd=self.target,
                stdin='{"source":"startup"}', env={"BRAIN_MAX_KB": "1"})
        self.assertIn("brain truncated at 1 KB", r.stdout)

    def test_pre_compact_blocks_auto_once_and_never_manual(self):
        hook = ".claude/hooks/brain_pre_compact.py"
        self.assertNotIn('"decision"', run([hook], self.target, '{"trigger":"manual"}').stdout)
        first = run([hook], self.target, '{"trigger":"auto"}').stdout
        self.assertEqual(json.loads(first)["decision"], "block")
        second = run([hook], self.target, '{"trigger":"auto"}').stdout
        self.assertEqual(second.strip(), "", "second auto compaction must be let through")

    def test_cli_show_and_lint(self):
        r = run([str(REPO / "brain.py"), "show"], cwd=self.target)
        self.assertEqual(r.returncode, 0)
        self.assertIn("# WORKSPACE BRAIN", r.stdout)
        r = run([str(REPO / "brain.py"), "lint"], cwd=self.target)
        self.assertIn("Score:", r.stdout)

    def test_cli_eval_dry_run_uses_project_brain(self):
        r = run([str(REPO / "brain.py"), "eval", "--dry-run"], cwd=self.target)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(str(self.target.resolve() / "WORKSPACE_BRAIN.md"), r.stdout)
        self.assertIn("no API calls made", r.stdout)


    def test_cli_serve_finds_viewer_outside_project(self):
        import socket
        import time
        import urllib.request
        with socket.socket() as s:
            s.bind(("localhost", 0))
            port = s.getsockname()[1]
        env = dict(os.environ, BROWSER="true" if os.name != "nt" else "")
        proc = subprocess.Popen(
            [PY, str(REPO / "brain.py"), "serve", "--no-browser", "--port", str(port)],
            cwd=str(self.target), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            base = "http://localhost:%d/" % port
            for _ in range(50):
                try:
                    viewer = urllib.request.urlopen(base + "brain-viewer.html").read()
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                self.fail("serve did not answer")
            self.assertIn(b"<html", viewer.lower())
            brain = urllib.request.urlopen(base + "WORKSPACE_BRAIN.md").read()
            self.assertIn(b"# WORKSPACE BRAIN", brain)
            (self.target / "another-note.md").write_text("private", encoding="utf-8")
            for path in ("", "another-note.md", "unused.md"):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(base + path)
                self.assertEqual(error.exception.code, 404)
        finally:
            proc.terminate()
            proc.wait(timeout=10)

if __name__ == "__main__":
    unittest.main()
