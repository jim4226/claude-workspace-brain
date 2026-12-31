"""Exercise real local Git history and viewer startup, without account settings."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

from brain_handoff import LIMIT

CLI = str(Path(__file__).resolve().parents[1] / "brain.py")


def run_cli(folder, *args, env=None):
    return subprocess.run([sys.executable, CLI, *map(str, args)], cwd=folder, env=env,
                          capture_output=True, encoding="utf-8", timeout=15)


class ViewerStartup(unittest.TestCase):
    def test_reports_unavailable_port_instead_of_a_traceback(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as busy:
            (Path(folder) / "WORKSPACE_BRAIN.md").write_bytes(b"# Demo")
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            for port in (busy.getsockname()[1], 65536, -1):
                with self.subTest(port=port):
                    result = run_cli(folder, "serve", "--port", port, "--no-browser")
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(str(port), result.stderr)
                    self.assertIn("--port 0", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


@unittest.skipUnless(shutil.which("git"), "Git is optional")
class History(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.note = self.repo / "team notes" / "shift [1].md"
        self.note.parent.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org",
                        GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org")
        self.git("init", "--quiet")
        self.note.write_bytes(b"## ACTIVE THREADS\n- (blocked) JOB-2 Load\n- (held) JOB-3 Pause\n")
        (self.repo / self.note.name).write_bytes(b"## ACTIVE THREADS\n- (wrong) JOB-9 Skip\n")
        self.base = self.commit()
        self.note.write_bytes(b"## ACTIVE THREADS\n- (ready) JOB-2 Load\n")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env,
                                       encoding="utf-8", stderr=subprocess.STDOUT).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "Record the current shift")
        return self.git("rev-parse", "HEAD")

    def compare(self, ref, *args):
        return run_cli(self.repo, "handoff", "--brain", self.note.relative_to(self.repo),
                       "--since-git", ref, *args, env=self.env)

    def test_uses_committed_blob_and_current_file_without_touching_the_index(self):
        self.git("add", ".")
        self.note.write_bytes(b"## ACTIVE THREADS\r\n- (tested) JOB-2 Load\r\n")
        before = self.git("status", "--porcelain")
        index = self.git("write-tree")
        result = self.compare("HEAD", "--check", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["previous_commit"], self.base)
        self.assertIn(self.base[:12], data["previous"])
        self.assertNotIn(str(self.repo), result.stdout)
        missing, changed = data["rows"]
        self.assertEqual((missing["ticket"], missing["change"]), ("JOB-3", "missing"))
        self.assertEqual(changed["previous"][0]["status"], "blocked")
        self.assertEqual(changed["current"][0]["status"], "tested")
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertEqual(self.git("write-tree"), index)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_parallel_copy_shares_the_committed_baseline(self):
        peer = self.repo / "team.md"
        peer.write_bytes(b"## ACTIVE THREADS\n- (hold) JOB-2 Wait\n- (held) JOB-3 Pause\n")
        before = self.git("status", "--porcelain")
        result = self.compare("HEAD", "--parallel", peer, "--check", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["previous_commit"], self.base)
        self.assertEqual(data["parallel"], "team.md")
        self.assertEqual({r["ticket"]: r["change"] for r in data["rows"]},
                         {"JOB-2": "conflict", "JOB-3": "dropped"})
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_ancestor_and_tag_identify_the_same_report(self):
        self.git("tag", "handoffs/start")
        self.commit()
        for ref in ("HEAD~1", "handoffs/start", self.base[:12]):
            with self.subTest(ref=ref):
                report = self.compare(ref, "--format", "html")
                self.assertEqual(report.returncode, 0, report.stderr)
                self.assertIn(self.base[:12], report.stdout)
                self.assertIn("JOB-3", report.stdout)
                self.assertNotIn("JOB-9", report.stdout)

    def test_missing_or_ambiguous_source_stops_before_creating_report(self):
        out = self.repo / "report.html"
        for args in [("absent",), ("HEAD", "--since", self.note), ("HEAD:README.md",),
                     ("--help",), ("HEAD..HEAD",)]:
            with self.subTest(args=args):
                result = self.compare(*args, "--out", out)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(out.exists())
                self.assertNotIn("Traceback", result.stderr)
        self.note = self.note.rename(self.note.with_name("new.md"))
        self.assertEqual(self.compare("HEAD").returncode, 2)

    def test_large_or_binary_git_note_rejected(self):
        for content in [b"x" * (LIMIT + 1), b"## ACTIVE THREADS\n\0data"]:
            self.note.write_bytes(content)
            self.commit()
            self.note.write_bytes(b"## ACTIVE THREADS\n- (done) JOB-2 Ready\n")
            result = self.compare("HEAD")
            self.assertEqual(result.returncode, 2)
            self.assertIn("512 KiB", result.stderr)

    def test_default_note_uses_its_own_repo_even_with_an_inherited_git_dir(self):
        note = self.repo / "WORKSPACE_BRAIN.md"
        note.write_bytes(b"## ACTIVE THREADS\n- (blocked) JOB-4 Wait\n")
        commit = self.commit()
        note.write_bytes(b"## ACTIVE THREADS\n- (ready) JOB-4 Proceed\n")
        self.env["GIT_DIR"] = str(self.repo / "unrelated")
        report = run_cli(self.repo, "handoff", "--since-git", "HEAD", "--check", env=self.env)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertIn(commit[:12], report.stdout)
        self.assertIn("Changed", report.stdout)
        self.assertIn("(ready) JOB-4 Proceed", report.stdout)

    def test_no_silent_fallback_without_git(self):
        self.env["PATH"] = str(self.repo)
        result = self.compare("HEAD")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Git", result.stderr)
        self.assertEqual(run_cli(self.repo, "handoff", "--brain", self.note,
                                 env=self.env).returncode, 0)
