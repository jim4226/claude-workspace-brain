"""Replay the published scores offline and inspect what the aggregate tie hides."""
import json
import re
from collections import Counter
from math import isclose
from pathlib import Path
from statistics import mean

from eval import compare, rotate

DATA = Path(__file__).with_name("evidence")


def load(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


def require(value, detail):
    if not value:
        raise ValueError(detail)


def raw_study(name):
    """Recompute answers from the frozen prompts and the recorded responses."""
    rec = load(name)
    plan = compare.build_plan() if name == "comparison" else rotate.rotated_plan()
    require(compare.fingerprint(plan) == rec["plan_sha256"], "Prompt plan changed: " + name)
    require(all(a["model"] == rec["model"] for a in rec["responses"]), "Mixed model IDs")
    analyze = compare.summarize if name == "comparison" else rotate.analyze
    require(analyze(plan, rec["responses"]) == rec["summary"], "Score mismatch: " + name)
    return plan, rec


def trials():
    """Group real outputs into question/order triples. Preserve the on-screen options."""
    plan, rec = raw_study("rotation")
    rows = {}
    for p, r in zip(plan, rec["responses"]):
        key = (p["id"], p["rotation"])
        row = rows.setdefault(key, {"id": p["id"], "order": p["rotation"] + 1,
                                    "key": p["key"], "options": p["options"], "picks": {}})
        require(row["options"] == p["options"] and row["key"] == p["key"], "Unpaired choices")
        row["picks"][p["arm"]] = r["reply"]
    return [rows[key] for key in sorted(rows)]


def breakdown(rows):
    by_kind = {a: Counter() for a in compare.ARMS}
    paired = Counter()
    for row in rows:
        kind = row["id"].split("/")[1]
        hit = {a: row["picks"][a] == row["key"] for a in compare.ARMS}
        for arm in compare.ARMS:
            by_kind[arm][kind] += int(hit[arm])
        paired[("both" if hit["summary"] else "structured") if hit["structured"]
               else ("summary" if hit["summary"] else "neither")] += 1
    return by_kind, paired


def plugin_run(name):
    """Check CLI aggregates against saved grader decisions, without a model or SDK.

    The exports do not include private traces. This checks arithmetic and tool counts,
    not whether an automated text check captures all the nuances in an answer.
    """
    data = load(name)
    stats = data["aggregates"]
    cases = data["cases"]
    require(len(cases) == len({c["name"] for c in cases}) == stats["casesTotal"], "Bad cases")
    paired = "meanDelta" in stats
    arms = ("with", "without") if paired else ("with",)
    for case in cases:
        require(set(case["arms"]) == set(arms), "Missing run")
        for arm in case["arms"].values():
            checks = [g["passed"] for g in arm["checks"] if g["scored"]]
            require(checks and isclose(mean(checks), arm["score"]), "Grader mismatch")
            require(arm["passed"] == (arm["score"] >= data["threshold"]), "Pass mismatch")
            require(arm["handoff_calls"] <= arm["tools"].count("Skill"), "Invalid call count")
            for g in arm["checks"]:
                if g["name"] in ("handoff-used", "no-handoff"):
                    require(g["passed"] == ((arm["handoff_calls"] > 0) == (g["name"] == "handoff-used")),
                            "Inconsistent tool grader")
    scores = {a: mean(c["arms"][a]["score"] for c in cases) for a in arms}
    passes = {a: sum(c["arms"][a]["passed"] for c in cases) for a in arms}
    require(isclose(scores["with"], stats["overallScore"]), "Mean mismatch")
    require(passes["with"] == stats["casesPassed"], "Pass count mismatch")
    require(isclose(passes["with"] / len(cases), stats["overallPassRate"]), "Rate mismatch")
    if paired:
        require(isclose(scores["with"] - scores["without"], stats["meanDelta"], abs_tol=1e-8),
                "Delta mismatch")
    return scores, passes, len(cases), sum(c["arms"]["with"]["handoff_calls"] > 0 for c in cases)


RECHECKS = {
    "paired-v4": "evals",
    "skill-v4": "skill-smoke",
    "slash-v4": "slash-checks",
    "transfer-before": "transfer-checks",
    "transfer-after": "transfer-checks",
    "transfer-direct": "transfer-checks",
}


def recheck_answers(name, run):
    """Independently replay the exact regex subset used in our synthetic cases."""
    from eval.direct import PREFIX
    cases = {case["name"]: case for case in run["cases"]}
    configs = sorted((DATA.parents[1] / RECHECKS[name]).glob("*/case.yaml"))
    expected = set()
    for path in configs:
        spec = path.read_text(encoding="utf-8")
        if name == "transfer-direct" and "  - name: no-handoff" in spec:
            continue
        key = path.parent.name
        expected.add(key)
        require(key in cases, f"Missing case {key}")
        case = cases[key]
        prompt = spec.split("  prompt: >-\n    ", 1)[1].split("\ngraders:", 1)[0]
        if name == "transfer-direct":
            prompt = PREFIX + prompt
        require(case["task"] == prompt, f"Changed prompt: {key}")
        rules = re.findall(
            r"  - name: ([\w-]+)\n    type: regex\n    target: last_message\n"
            r"    pattern: '([^\n]+)'\n    flags: i", spec)
        require(len(rules) == spec.count("type: regex") > 0, "Unsupported test definition")
        for side, arm in case["arms"].items():
            checks = {c["name"]: c for c in arm["checks"]}
            wanted = {label for label, _ in rules}
            if "  - name: no-handoff" in spec:
                wanted.add("no-handoff")
            if side == "with" and name != "transfer-direct" and "  - name: handoff-used" in spec:
                wanted.add("handoff-used")
            require(set(checks) == wanted and len(checks) == len(arm["checks"]),
                    f"Grader set changed: {key}/{side}")
            for label, pattern in rules:
                matched = re.search(pattern.replace("''", "'"), arm["answer"], re.I) is not None
                check = checks[label]
                require(check["scored"] and matched == check["passed"],
                        f"Answer mismatch: {key}/{side}/{label}")
    require(set(cases) == expected, "Suite membership changed")


def main():
    print("Unconstrained:", raw_study("comparison")[1]["summary"]["correct"])
    rows = trials()
    by_kind, paired = breakdown(rows)
    print("Rotated:", {a: sum(v.values()) for a, v in by_kind.items()})
    for arm, kinds in by_kind.items():
        print(arm, dict(kinds), "current + update + unknown:",
              sum(kinds[k] for k in ("current", "update", "unknown")))
    print("Structured vs summary:", dict(paired))
    for row in rows:
        if row["picks"]["structured"] != row["picks"]["summary"]:
            print(row["id"], row["order"], {a: row["options"]["ABCD".index(p)]
                                           for a, p in row["picks"].items()})
    print("CLI extracts (scores, passes, cases, Skill tool calls in distinct cases):")
    for name in ("plugin-first", "skill-first", "plugin-interim", "skill-interim",
                 "plugin-paired", "skill-explicit", "slash"):
        print(name, *plugin_run(name))
    for name in RECHECKS:
        recheck_answers(name, load(name))
        print(name, *plugin_run(name))


if __name__ == "__main__":
    main()
