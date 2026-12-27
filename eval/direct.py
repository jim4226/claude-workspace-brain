"""Derive a slash-command test from every positive transfer case, without editing it."""
from pathlib import Path
import shutil

SOURCE = Path(__file__).resolve().parents[1] / "transfer-checks"
DEST = SOURCE.parent / "generated-direct"
PREFIX = "/workspace-brain:handoff "


def build(dest=DEST):
    """Write a new directory only. Leave both source and earlier runs intact."""
    dest.mkdir(parents=True, exist_ok=False)
    made = []
    for case in sorted(SOURCE.glob("*/case.yaml")):
        text = case.read_text(encoding="utf-8")
        if "  - name: no-handoff\n" in text:
            continue
        # A slash invocation is expanded by Claude Code before the model runs.
        # The original tool-call telemetry cannot measure this form of loading.
        prompt_marker = "  prompt: >-\n    "
        text, sep, telemetry = text.partition("  - name: handoff-used\n")
        if not sep or "type: tool_used" not in telemetry or "  - name:" in telemetry:
            raise ValueError(f"Unexpected grader layout in {case}")
        if text.count(prompt_marker) != 1:
            raise ValueError(f"Expected exactly one prompt in {case}")
        target = dest / case.parent.name
        target.mkdir()
        out = text.replace(prompt_marker, prompt_marker + PREFIX)
        (target / case.name).write_bytes(out.encode("utf-8"))
        fixture = case.with_name("fixture.sh")
        if fixture.exists():
            shutil.copyfile(fixture, target / fixture.name)
        made.append(case.parent.name)
    return made


if __name__ == "__main__":
    print("Prepared direct calls for:", ", ".join(build()))
