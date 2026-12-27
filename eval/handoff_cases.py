"""Offline side-by-side review of the same six tasks, including failures."""
from html import escape
from pathlib import Path
from eval import audit, direct


def _answer(label, arm):
    ok = arm["passed"]
    mark = "Pass" if ok else "Miss"
    css = "pass" if ok else "miss"
    failed = [g["name"] for g in arm["checks"] if g["scored"] and not g["passed"]]
    detail = "Passed the recorded checks" if not failed else "Missed " + ", ".join(failed)
    return (f'<div class="answer"><h3>{label} <span class="{css}">{mark}</span></h3>'
            f'<p>{escape(arm["answer"])}</p><small>{escape(detail)}</small></div>')


def render():
    regular = audit.load("transfer-after")
    explicit = audit.load("transfer-direct")
    for name, data in [("transfer-after", regular), ("transfer-direct", explicit)]:
        audit.recheck_answers(name, data)
        audit.plugin_run(name)
    by_key = {case["name"]: case for case in regular["cases"]}
    blocks, scores = [], [0, 0]
    for idx, forced in enumerate(explicit["cases"], 1):
        key = forced["name"]
        auto = by_key[key]
        audit.require(direct.PREFIX + auto["task"] == forced["task"], "Different question")
        ordinary, slash = auto["arms"]["with"], forced["arms"]["with"]
        scores[0] += ordinary["passed"]
        scores[1] += slash["passed"]
        fixture = direct.SOURCE / key / "fixture.sh"
        note = ""
        if fixture.exists():
            body = fixture.read_text(encoding="utf-8").partition("'END_NOTE'\n")[2]
            audit.require(body.rstrip().endswith("END_NOTE"), "Unknown fixture format")
            note = '<pre>' + escape(body.rsplit("\nEND_NOTE", 1)[0]) + '</pre>'
        blocks.append(
            f'<section><h2>{idx:02d} / {escape(key.replace("-", " ").capitalize())}</h2>'
            f'<p class="question">{escape(auto["task"])}</p>{note}<div class="pair">'
            + _answer("Ordinary request", ordinary) + _answer("Direct command", slash)
            + '</div></section>')
    total = len(blocks)
    top = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Six handoffs · Workspace Brain</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:#f7f7f3;color:#182d30;font:16px/1.55 system-ui,sans-serif}}
main{{max-width:1080px;margin:auto;padding:40px 5%;overflow-wrap:anywhere}}
header{{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;padding-bottom:14px;border-bottom:1px solid #bcc9c6}}
h1{{font:600 clamp(36px,5vw,54px)/1.1 Georgia,serif;letter-spacing:-1px;margin:34px 0 12px}}
p{{max-width:79ch}}h2{{font:600 21px/1.3 Georgia,serif}}
h3{{font-size:15px;margin:0;display:flex;justify-content:space-between;gap:8px;align-items:center}}
small,footer,header{{color:#495f62;font-size:14px}}
section,footer{{border-top:1px solid #c2ceca;padding:12px 0 26px;break-inside:avoid}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.answer{{background:white;border:1px solid #d3dcda;border-radius:8px;padding:20px;min-width:0}}
.answer p,pre{{white-space:pre-wrap;overflow-wrap:anywhere}}
pre{{padding:14px;background:#e9efeb;font:14px/1.6 ui-monospace,monospace}}
.pass,.miss{{border-radius:4px;padding:3px 8px;font-size:13px;font-weight:600}}
.pass{{background:#dceee8;color:#105b45}}.miss{{background:#fbe8da;color:#8f411b}}
.score{{font-size:19px;margin:16px 0 26px}}.score b{{font-size:29px;letter-spacing:-1px}}
@media(max-width:660px){{.pair{{grid-template-columns:1fr}}main{{padding-top:21px}}}}
</style>
</head>
<body><main><header><strong>Workspace Brain</strong><span>Claude Code · Local Qwen3-4B · Recorded outputs</span></header>
<h1>What changed with a direct handoff?</h1>
<p>The same plugin, six fictional requests and one change to the prompt. In the right column
each request starts with <code>/workspace-brain:handoff</code>. Both runs have access to the same notes.</p>
<div class="score"><b>{scores[0]}/{total}</b> ordinary requests passed · <b>{scores[1]}/{total}</b> direct commands passed</div>"""
    return top + "".join(blocks) + """
<footer>One run per condition. We excluded two unrelated controls from both columns.
These checks score specific phrases and formats, so a valid fact can fail a format check
and an overlong answer can pass. The model was local Qwen, not a hosted Claude model.
No customer data or real workflow outcomes were evaluated.</footer></main></body></html>
"""


if __name__ == "__main__":
    report = Path(__file__).with_name("results") / "direct-review.html"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_bytes(render().encode("utf-8"))
    print(report)
