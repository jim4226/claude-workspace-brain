"""Compare the recorded handoffs and display a separate retrospective review."""
import hashlib
import json
from html import escape
from pathlib import Path
from eval import audit, direct


CONDITIONS = {"without": "No plugin", "with": "Ordinary request", "direct": "Direct command"}


def _fixture(key):
    """Display the supplied note without executing its fixture script."""
    path = direct.SOURCE / key / "fixture.sh"
    if not path.exists():
        return ""
    body = path.read_text(encoding="utf-8").partition("'END_NOTE'\n")[2]
    note, marker, rest = body.rpartition("\nEND_NOTE")
    audit.require(note and marker and not rest.strip(), "Unknown fixture format")
    return note


def review_cases():
    """Join by case name. Never apply annotations to a new or edited run."""
    regular = audit.load("transfer-after")
    explicit = audit.load("transfer-direct")
    reviews = audit.load("transfer-review")
    for name, data in [("transfer-after", regular), ("transfer-direct", explicit)]:
        audit.recheck_answers(name, data)
        audit.plugin_run(name)
    for field in ("cli", "version", "model", "backend", "source_commit", "threshold"):
        audit.require(regular[field] == explicit[field], "Different " + field)

    by_key = {case["name"]: case for case in regular["cases"]}
    forced = {case["name"]: case for case in explicit["cases"]}
    audit.require(set(by_key) == set(reviews["cases"]), "Review cases changed")
    notes = {key: _fixture(key) for key in by_key}
    source = json.dumps([regular, explicit, notes], sort_keys=True, ensure_ascii=False)
    audit.require(hashlib.sha256(source.encode("utf-8")).hexdigest() == reviews["source_sha256"],
                  "Saved responses or fixtures changed. Review the annotations again.")
    rows = []
    for key, case in by_key.items():
        arms = dict(case["arms"])
        if key in forced:
            audit.require(direct.PREFIX + case["task"] == forced[key]["task"], "Different question")
            arms["direct"] = forced[key]["arms"]["with"]
        review = reviews["cases"][key]
        audit.require(set(review["arms"]) == set(arms), f"Review conditions changed for {key}")
        for side, annotation in review["arms"].items():
            audit.require(annotation["conclusion"] in ("supported", "wrong", "missing")
                          and type(annotation["format"]) is bool and annotation["reason"].strip(),
                          f"Invalid review for {key}/{side}")
        rows.append({"key": key, "task": case["task"], "note": notes[key],
                     "arms": arms, "review": review})
    return rows


def summarize(rows):
    """Only handoffs have all three conditions. Keep the unrelated controls separate."""
    handoffs = [row for row in rows if "direct" in row["arms"]]
    totals = {}
    for side in CONDITIONS:
        records = [row["arms"][side] for row in handoffs]
        reviews = [row["review"]["arms"][side] for row in handoffs]
        totals[side] = {
            "cases": len(records),
            "passed": sum(arm["passed"] for arm in records),
            "supported": sum(a["conclusion"] == "supported" for a in reviews),
            "format": sum(a["format"] for a in reviews),
            "calls": sum(arm["handoff_calls"] > 0 for arm in records),
        }
    return totals


def _answer(label, arm, review):
    ok = arm["passed"]
    mark = "Pass" if ok else "Miss"
    css = "pass" if ok else "miss"
    failed = [g["name"] for g in arm["checks"] if g["scored"] and not g["passed"]]
    detail = "All recorded checks passed" if not failed else "Missed " + ", ".join(failed)
    form = "met" if review["format"] else "missed"
    return (f'<div class="answer"><h3>{label} <span class="{css}">{mark}</span></h3>'
            f'<small>{escape(detail)}<br>Logged handoff calls <b>{arm["handoff_calls"]}</b></small>'
            f'<p>{escape(arm["answer"])}</p>'
            f'<aside><b>Conclusion {review["conclusion"]} · Format {form}</b><br>'
            f'{escape(review["reason"])}</aside></div>')


def _case(row):
    title = escape(row["key"].replace("-", " ").capitalize())
    note = f'<pre>{escape(row["note"])}</pre>' if row["note"] else ""
    review = row["review"]
    answers = "".join(_answer(label, row["arms"][side], review["arms"][side])
                      for side, label in CONDITIONS.items() if side in row["arms"])
    return (f'<section id="{escape(row["key"])}"><h2>{title}</h2><p>{escape(row["task"])}</p>{note}'
            f'<dl><dt>Expected answer</dt><dd>{escape(review["expected"])}</dd>'
            f'<dt>Requested format</dt><dd>{escape(review["format"])}</dd></dl>'
            f'<div class="answers">{answers}</div></section>')


def render():
    rows = review_cases()
    table = ""
    for side, counts in summarize(rows).items():
        cells = "".join(f'<td>{counts[field]}/{counts["cases"]}</td>'
                        for field in ("passed", "calls", "supported", "format"))
        table += f'<tr><th scope="row">{CONDITIONS[side]}</th>{cells}</tr>'
    handoffs = "".join(_case(row) for row in rows if "direct" in row["arms"])
    controls = "".join(_case(row) for row in rows if "direct" not in row["arms"])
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
main{{max-width:1260px;margin:auto;padding:40px 5%;overflow-wrap:anywhere}}
header{{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;padding-bottom:14px;border-bottom:1px solid #bcc9c6}}
h1{{font:600 clamp(36px,5vw,54px)/1.1 Georgia,serif;letter-spacing:-1px;margin:34px 0 12px}}
p{{max-width:79ch}}h2{{font:600 21px/1.3 Georgia,serif}}
h3{{font-size:15px;margin:0;display:flex;justify-content:space-between;gap:8px;align-items:center}}
small,footer,header{{color:#495f62;font-size:14px}}
section,footer{{border-top:1px solid #c2ceca;padding:12px 0 26px;break-inside:avoid}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:3px 16px}}dt{{font-weight:650}}dd{{margin:0}}
.answers{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,265px),1fr));gap:12px}}
.answer{{background:white;border:1px solid #d3dcda;border-radius:8px;padding:17px;min-width:0;
display:flex;flex-direction:column}}
.answer small{{margin-top:6px}}
.answer aside{{font-size:14px;margin-top:auto;padding-top:12px;border-top:1px solid #c2ceca;color:#31545a}}
.answer p,pre{{white-space:pre-wrap;overflow-wrap:anywhere}}
pre{{padding:14px;background:#e9efeb;font:14px/1.6 ui-monospace,monospace}}
.pass,.miss{{border-radius:4px;padding:3px 8px;font-size:13px;font-weight:600}}
.pass{{background:#dceee8;color:#105b45}}.miss{{background:#fbe8da;color:#8f411b}}
.totals{{overflow:auto}}
table{{border-collapse:collapse;width:100%;background:white;font-variant-numeric:tabular-nums;
overflow-wrap:normal}}
th,td{{text-align:center;padding:10px;border-bottom:1px solid #d3dcda}}
th[scope=row]{{text-align:left}} thead{{background:#e9efeb;font-size:14px}}
thead tr:first-child th:last-child{{background:#f2e8cd}}
@media(max-width:660px){{
main{{padding-top:21px}}dl{{display:block}}dd{{margin-bottom:8px}}
table{{font-size:13px}}thead{{font-size:12px}}th,td{{padding:7px 4px}}
}}
</style>
</head>
<body><main><header><strong>Workspace Brain</strong><span>Claude Code · Local Qwen3-4B · Recorded outputs</span></header>
<h1>What changed with a direct handoff?</h1>
<p>Direct commands passed four more cases than ordinary requests. Two corrected or supplied
missing facts. Two shortened an answer that already gave the requested information.</p>
<div class="totals" role="region" aria-label="Six handoffs by condition" tabindex="0">
<table><thead>
<tr><th scope="col" rowspan="2">Six handoffs</th><th scope="colgroup" colspan="2">Original records</th>
<th scope="colgroup" colspan="2">Retrospective review</th></tr>
<tr><th scope="col">Passed</th><th scope="col">Skill call</th>
<th scope="col">Supported conclusion</th><th scope="col">Met format</th></tr>
</thead><tbody>{table}</tbody></table></div>
<p><b>Original records.</b> Pass and Miss use the published checks. Each direct prompt added
<code>/workspace-brain:handoff</code> to the question shown. The call column counts cases
with a separate matching Skill tool call. A slash command does not require that extra call.</p>
<p><b>Retrospective review.</b> These AI-assisted annotations were written after reading the answers.
They cover the main conclusion and the requested form separately. A supported conclusion can still
include an unsupported aside. No new model run or independent grading took place.</p>"""
    return top + handoffs + """
<h2>Two unrelated controls</h2>
<p>Only the paired run included these requests. They are excluded from all totals above.</p>""" + controls + """
<footer>One response per condition on fictional examples. The direct run followed
inspection of the paired results. These observations apply to this local Qwen run only.</footer>
</main></body></html>
"""


if __name__ == "__main__":
    report = Path(__file__).with_name("results") / "direct-review.html"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_bytes(render().encode("utf-8"))
    print(report)
