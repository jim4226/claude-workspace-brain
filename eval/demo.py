"""Build a self-contained inspection page from recorded local responses, offline."""
import argparse
import json
from pathlib import Path

from eval import audit, compare


def render():
    rows = audit.trials()
    by_kind, paired = audit.breakdown(rows)
    questions = {}
    for project, q, _ in compare.cases():
        questions[project["id"] + "/" + q["kind"]] = q["ask"]
    projects = {p["id"]: dict(update=p["update"], history=p["history"])
                for p in json.loads(compare.DATA.read_text(encoding="utf-8"))}
    payload = dict(rows=rows, projects=projects, questions=questions, paired=paired,
                   counts={a: sum(t.values()) for a, t in by_kind.items()})
    # Prevent any fixture text from closing the application/json element.
    data = json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")
    html = Path(__file__).with_name("demo.html").read_text(encoding="utf-8")
    return html.replace("{{HANDOFF_DATA}}", data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path("eval/results/handoff.html"))
    args = p.parse_args()
    html = render()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print("Open this local file in your browser:", args.output.resolve())


if __name__ == "__main__":
    main()
