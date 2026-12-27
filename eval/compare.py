"""Paired, closed-choice comparison on synthetic handoffs. No reading user files."""
from __future__ import annotations

import argparse
import collections
import hashlib
import itertools
import json
import os
import random
import sys
from pathlib import Path
from urllib.parse import urlparse

DATA = Path(__file__).with_name("handoffs.json")
ARMS = ("structured", "summary", "none")
KINDS = ("history", "current", "update", "apply", "unknown")
SEED = 417
POLICY = (
    "You are taking over an interrupted software or operations project. "
    "Use only the evidence below. New information supersedes past notes where "
    "they conflict. Apply recorded criteria exactly. If the evidence is insufficient, "
    "choose Unknown. Answer with one letter only: A, B, C or D."
)


def cases():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    seen = set()
    for project in data:
        name = project["id"]
        if name in seen or not all(project["history"].values()) or not project["update"]:
            raise ValueError("Bad or repeated handoff: " + name)
        seen.add(name)
        questions = project["questions"]
        if sorted(q["kind"] for q in questions) != sorted(KINDS):
            raise ValueError("A task type is missing or duplicated: " + name)
        for q in questions:
            opts = [q["answer"]] + q["other"]
            if q["answer"] != "Unknown":
                opts.append("Unknown")
            if len(opts) != 4 or len(set(opts)) != 4:
                raise ValueError("Expected four unique options: " + q["ask"])
            yield project, q, opts


def evidence(project, arm):
    history = project["history"]
    if arm == "structured":
        return "\n\n".join("## " + k.upper() + "\n" + v for k, v in history.items())
    if arm == "summary":
        return " ".join(history.values())
    if arm == "none":
        return ""
    raise ValueError(arm)


def build_plan(seed=SEED):
    """Fix option order within each triplet. Shuffle both tasks and arm order."""
    rng = random.Random(seed)
    tasks = list(cases())
    rng.shuffle(tasks)
    slots = [i % 4 for i in range(len(tasks))]
    rng.shuffle(slots)
    plan = []
    for (project, q, options), index in zip(tasks, slots):
        other = options[1:]
        rng.shuffle(other)
        other.insert(index, options[0])
        choices = "\n".join(letter + ". " + text for letter, text in zip("ABCD", other))
        arms = list(ARMS)
        rng.shuffle(arms)
        for arm in arms:
            prompt = ("Prior notes:\n" + evidence(project, arm) +
                      "\n\nLatest update:\n" + project["update"] +
                      "\n\n" + q["ask"] + "\n" + choices)
            plan.append({"id": project["id"] + "/" + q["kind"], "arm": arm, "options": other,
                         "prompt": prompt, "key": "ABCD"[index],
                         "unknown": "ABCD"[other.index("Unknown")]})
    return plan


def choice(reply, options):
    """Allow an exact label or the complete displayed option, never a substring."""
    normalized = reply.strip().rstrip(".").strip().casefold()
    for label, value in zip("ABCD", options):
        if normalized in (label.lower(), (label + ". " + value).casefold()):
            return label
    return None


def fingerprint(plan):
    data = json.dumps([POLICY, plan], sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def summarize(plan, responses):
    if len(plan) != len(responses) or not plan:
        raise ValueError("Missing answers. Never silently score a partial run.")
    scores = collections.defaultdict(dict)
    groups = {a: {k: 0 for k in KINDS} for a in ARMS}
    invalid = dict.fromkeys(ARMS, 0)
    for spec, answer in zip(plan, responses):
        key, arm = spec["id"], spec["arm"]
        if (answer["id"], answer["arm"]) != (key, arm) or arm in scores[key]:
            raise ValueError("Unexpected or duplicate response")
        letter = choice(answer["reply"], spec["options"])
        if letter is None:
            invalid[arm] += 1
        ok = letter == spec["key"]
        scores[key][arm] = ok
        groups[arm][key.split("/")[-1]] += int(ok)
    if any(set(row) != set(ARMS) for row in scores.values()):
        raise ValueError("Incomplete triplet")
    pairs = {}
    for a, b in itertools.combinations(ARMS, 2):
        rows = list(scores.values())
        pairs[a + "_vs_" + b] = {
            "both_right": sum(r[a] and r[b] for r in rows),
            "first_only": sum(r[a] and not r[b] for r in rows),
            "second_only": sum(r[b] and not r[a] for r in rows),
            "both_wrong": sum(not r[a] and not r[b] for r in rows),
        }
    return {"questions_per_arm": len(scores), "correct": {a: sum(g.values()) for a, g in groups.items()},
            "correct_by_type": groups, "invalid": invalid, "paired": pairs}


def ask(client, model, prompt):
    response = client.messages.create(model=model, max_tokens=48, system=POLICY,
                                      messages=[{"role": "user", "content": prompt}])
    if response.stop_reason not in ("end_turn", "max_tokens", "stop_sequence"):
        raise ValueError("Unexpected stop reason: " + str(response.stop_reason))
    text = "".join(p.text for p in response.content if p.type == "text")
    return text.strip(), response.model


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--model")
    p.add_argument("--local-url", help="Loopback Anthropic-compatible server, e.g. http://127.0.0.1:8080")
    p.add_argument("--output", type=Path)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--run", action="store_true")
    modes.add_argument("--verify", type=Path)
    args = p.parse_args(argv)
    plan = build_plan(args.seed)
    digest = fingerprint(plan)
    print("Plan", digest, len(plan), "independent requests", flush=True)
    if args.dry_run:
        print(POLICY)
        for item in plan[:3]:
            print("\n[" + item["arm"] + "]\n" + item["prompt"])
        return 0
    if args.verify:
        record = json.loads(args.verify.read_text(encoding="utf-8"))
        if record["plan_sha256"] != digest or record["seed"] != args.seed:
            p.error("Run and evaluation plan do not match")
        summary = summarize(plan, record["responses"])
        if summary != record["summary"]:
            p.error("Stored scores differ from scores computed from raw answers")
        print(json.dumps(summary, indent=2))
        return 0
    if not args.output or args.output.exists() or not args.model:
        p.error("Specify --model and a new --output file")
    if args.local_url:
        u = urlparse(args.local_url)
        if (u.scheme != "http" or u.hostname not in ("localhost", "127.0.0.1", "::1")
                or u.username or u.password or u.path not in ("", "/") or u.query or u.fragment):
            p.error("--local-url requires a loopback HTTP origin")
        import anthropic
        # Explicitly override both fields: the SDK also reads cloud credentials
        # from the environment. Do not send either of those to a local server.
        local_key = os.environ.get("WORKSPACE_EVAL_LOCAL_KEY") or "local"
        client = anthropic.Anthropic(base_url=args.local_url, api_key=local_key,
                                     auth_token=local_key, max_retries=0, timeout=90.0)
    else:
        from eval.abtest import get_client
        client = get_client()
    results = []
    for n, item in enumerate(plan, 1):
        answer, actual_model = ask(client, args.model, item["prompt"])
        results.append({"id": item["id"], "arm": item["arm"], "reply": answer,
                        "model": actual_model})
        if n % 15 == 0:
            print(f"{n}/{len(plan)}", flush=True)
    summary = summarize(plan, results)
    record = {"plan_sha256": digest, "seed": args.seed, "model": args.model,
              "backend": "local" if args.local_url else "sdk", "summary": summary,
              "responses": results}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
