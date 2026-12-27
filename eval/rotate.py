"""Local llama.cpp sensitivity check for the fixed three-way handoff study."""
import argparse
import http.client
import json
import os
from pathlib import Path
import random

from eval.compare import ARMS, POLICY, SEED, build_plan, fingerprint, summarize


def rotated_plan():
    rows = build_plan()
    schedule = []
    for offset in range(4):
        for i in range(0, len(rows), 3):
            group = []
            for base in rows[i:i+3]:
                original = base["options"]
                options = original[offset:] + original[:offset]
                choices = "\n".join(label + ". " + s for label, s in zip("ABCD", options))
                row = dict(base, options=options, rotation=offset)
                row["prompt"] = base["prompt"].rsplit("\n", 4)[0] + "\n" + choices
                for field in ("key", "unknown"):
                    row[field] = "ABCD"[("ABCD".index(base[field]) - offset) % 4]
                group.append(row)
            schedule.append(group)
    rng = random.Random(SEED)
    rng.shuffle(schedule)
    for group in schedule:
        rng.shuffle(group)
    return [row for group in schedule for row in group]


def analyze(plan, answers):
    if len(plan) != len(answers):
        raise ValueError("Incomplete comparison")
    by_position = []
    for row, answer in zip(plan, answers):
        if answer["rotation"] != row["rotation"]:
            raise ValueError("Answer order changed")
        if answer["reply"] not in ("A", "B", "C", "D"):
            raise ValueError("Backend did not enforce the response grammar")
    for rotation in range(4):
        p, a = [[v for v in group if v["rotation"] == rotation] for group in (plan, answers)]
        by_position.append(summarize(p, a))
    stable = {arm: 0 for arm in ARMS}
    for arm in ARMS:
        ids = {row["id"] for row in plan}
        for task in ids:
            subset = [(row, reply) for row, reply in zip(plan, answers)
                      if row["arm"] == arm and row["id"] == task]
            if len(subset) != 4:
                raise ValueError("Expected four choices per task and arm")
            stable[arm] += int(all(row["key"] == reply["reply"] for row, reply in subset))
    totals = {a: sum(g["correct"][a] for g in by_position) for a in ARMS}
    return {"distinct_questions": len(plan)//12, "answers_per_arm": len(plan)//3,
            "correct": totals, "correct_in_all_four_orders": stable,
            "rotations": by_position}


def complete(spec, model, port):
    # No cloud API or proxy. Only the bundled fictional handoffs are used.
    params = {"model": model, "messages": [{"role": "system", "content": POLICY},
                                           {"role": "user", "content": spec["prompt"]}],
              "temperature": 0, "seed": SEED, "max_tokens": 1,
              "grammar": "root ::= [ABCD]"}
    headers = {"Content-Type": "application/json"}
    if os.getenv("WORKSPACE_EVAL_LOCAL_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["WORKSPACE_EVAL_LOCAL_KEY"]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
    try:
        conn.request("POST", "/v1/chat/completions", json.dumps(params), headers)
        reply = conn.getresponse()
        if reply.status != 200:
            raise RuntimeError("Local backend returned HTTP %s" % reply.status)
        result = json.loads(reply.read())
        letter = result["choices"][0]["message"]["content"].strip()
        return {"id": spec["id"], "arm": spec["arm"], "rotation": spec["rotation"],
                "reply": letter, "model": result["model"]}
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--run", action="store_true")
    p.add_argument("--model", default="qwen3-4b-instruct-2507")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    plan = rotated_plan()
    digest = fingerprint(plan)
    print("Plan", digest, len(plan), "independent requests")
    if args.dry_run:
        return
    if args.verify:
        r = json.loads(args.verify.read_text(encoding="utf-8"))
        if r["plan_sha256"] != digest or r["summary"] != analyze(plan, r["responses"]):
            p.error("Unmatched plan or inconsistent scores")
        print(r["summary"]["correct"], r["summary"]["correct_in_all_four_orders"])
        return
    if not args.output or args.output.exists():
        p.error("Supply a new path for --output")
    answers = []
    for i, row in enumerate(plan, 1):
        answers.append(complete(row, args.model, args.port))
        if i % 48 == 0:
            print(f"{i}/{len(plan)}", flush=True)
    summary = analyze(plan, answers)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump({"plan_sha256": digest, "model": args.model, "summary": summary,
                   "responses": answers}, f, indent=2)
        f.write("\n")
    print(summary["correct"], summary["correct_in_all_four_orders"])


if __name__ == "__main__":
    main()
