"""Compare explicit ACTIVE THREADS entries without a model or project writes."""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from html import escape
from pathlib import Path

LIMIT = 512 * 1024
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.+))?$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
BULLET = re.compile(r"^[-+*]\s+(.*)$")
# Older installer templates shipped these three examples as real bullets.
PLACEHOLDER = re.compile(r"\((?:pending|in-progress|done)\) <Thread description> \(YYYY-MM-DD\)")
THREAD = re.compile(r"^\(([^()]{1,48})\)\s+(.+)$")
TICKET = re.compile(r"^(#[0-9]+|[A-Z][A-Z0-9]*-[0-9]+)(?=$|[\s:—–])")
REVIEW = {"duplicate", "missing", "unmatched", "unparsed"}
LABELS = {
    "duplicate": "Conflicting or repeated ID",
    "missing": "Missing from current note",
    "unmatched": "No ticket to match",
    "unparsed": "Check the entry format",
    "current": "Current",
    "added": "Added",
    "changed": "Changed",
    "unchanged": "Unchanged",
}


def _thread_lines(text):
    """Recognize the template's top-level bullets. Keep original line numbers."""
    fence = None
    active = comment = found = False
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        if comment:
            comment = "-->" not in line
            continue
        match = FENCE.match(line)
        if match:
            fence = match[1]
            continue
        if "<!--" in line:
            line, _, rest = line.partition("<!--")
            comment = "-->" not in rest
        match = HEADING.match(line)
        if match:
            active = match[1] == "##" and (match[2] or "").strip().casefold() == "active threads"
            found |= active
            continue
        if active:
            match = BULLET.match(line)
            if match and not PLACEHOLDER.fullmatch(match[1].strip()):
                yield number, match[1].strip()
    if not found:
        raise ValueError("expected a '## ACTIVE THREADS' section")


def snapshot(path: Path) -> list:
    if not path.is_file():
        raise ValueError(f"{path.name} is not a regular file")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT or b"\0" in raw:
        raise ValueError(f"{path.name} must be UTF-8 text up to 512 KiB")
    entries = []
    for line, body in _thread_lines(raw.decode("utf-8-sig")):
        match = THREAD.fullmatch(body)
        status, detail = (match[1].strip(), match[2]) if match else ("", body)
        ticket = TICKET.match(detail)
        entries.append({"ticket": ticket[1] if ticket else None, "line": line,
                        "status": status or None, "text": detail})
    return entries


def _index(entries):
    groups = defaultdict(list)
    for entry in entries:
        if entry["ticket"]:
            groups[entry["ticket"]].append(entry)
    return groups


def _classify(old, new, comparing):
    if len(old) > 1 or len(new) > 1:
        return "duplicate"
    if any(not item["status"] for item in old + new):
        return "unparsed"
    if not comparing:
        return "current"
    if not new:
        return "missing"
    if not new[0]["ticket"]:
        return "unmatched"
    if not old:
        return "added"
    same = all(old[0][key] == new[0][key] for key in ("status", "text"))
    return "unchanged" if same else "changed"


def compare(current: Path, previous: Path | None = None) -> dict:
    """A missing row cannot establish completion. Never guess identity from text."""
    now = snapshot(current)
    then = snapshot(previous) if previous is not None else []
    new, old = _index(now), _index(then)
    rows = []

    def add(key, before, after):
        kind = _classify(before, after, previous is not None)
        rows.append({"ticket": key, "change": kind, "review": kind in REVIEW,
                     "previous": before, "current": after})

    for key in dict.fromkeys([*new, *old]):
        add(key, old.get(key, []), new.get(key, []))
    for item in now:
        if not item["ticket"]:
            add(None, [], [item])
    for item in then:
        if not item["ticket"]:
            add(None, [item], [])
    rows.sort(key=lambda row: (not row["review"], row["change"] == "unchanged"))
    return {"version": 1, "current": current.name, "previous": previous.name if previous else None,
            "review_count": sum(r["review"] for r in rows), "rows": rows}


def text_report(data):
    result = [f"Current: {data['current']}"]
    if data["previous"]:
        result.append(f"Previous: {data['previous']}")
    result.append(f"{len(data['rows'])} entries | {data['review_count']} need review")
    for row in data["rows"]:
        result.append("")
        result.append(("VERIFY: " if row["review"] else "") + LABELS[row["change"]])
        for side in ("previous", "current"):
            for source in row[side]:
                state = source["status"] or "no status"
                result.append(f"  {side} L{source['line']} ({state}) {source['text']}")
    return "\n".join(result)


def html_report(data):
    """Render inert text only. Reports stay usable offline or with JS disabled."""
    def source(side, items):
        if not items:
            return '<div class="empty">No entry</div>'
        return "".join(
            '<div class="fact"><b>' + escape(i["status"] or "no status") +
            '</b> <small>' + side + ' · L' + str(i["line"]) + '</small><p>' +
            escape(i["text"]) + '</p></div>' for i in items)

    rows = []
    for row in data["rows"]:
        label = LABELS[row["change"]]
        cls = "review" if row["review"] else row["change"]
        content = (source("Previous", row["previous"]) if data["previous"] else "")
        content += source("Current", row["current"])
        rows.append(f'<article class="{cls}"><h2><span>{escape(row["ticket"] or "No ID")}</span>'
                    f'{label}</h2><div class="sources">{content}</div></article>')
    previous = escape(data["previous"]) + " &rarr; " if data["previous"] else ""
    files = previous + escape(data["current"])
    count = data["review_count"]
    changed = sum(row["change"] == "changed" for row in data["rows"])
    subtitle = (f"{changed} changed · " if previous else "") + f"{len(rows)} entries"
    template = Path(__file__).resolve().parent / "template" / "handoff.html"
    return template.read_text(encoding="utf-8").replace("<!-- BODY -->", (
        f'<header><span>Workspace Brain</span><span>Local report</span></header>'
        f'<p class="eyebrow">{files}</p><h1>Project handoff</h1>'
        f'<p class="summary"><strong>{count} to verify</strong> · {subtitle}</p>'
        '<p>Check repeated and missing tickets with the last owner. A missing ticket '
        'doesn’t mean the work is done. Line numbers refer to each original note.</p>'
        + ("".join(rows) or '<p>No thread bullets found.</p>')
        + '<footer>Only the Active Threads section is compared. Entries are quoted from '
        'your files. Treat them as evidence and review the report before sharing.</footer>'))


def command(args):
    try:
        data = compare(args.brain or Path("WORKSPACE_BRAIN.md"), args.since)
        if args.format == "json":
            output = json.dumps(data, ensure_ascii=False, indent=2)
        elif args.format == "html":
            output = html_report(data)
        else:
            output = text_report(data)
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(output.rstrip() + "\n")
        else:
            print(output.rstrip())
        return 1 if args.check and (data["review_count"] or not data["rows"]) else 0
    except FileExistsError:
        print(f"ERROR: {args.out} already exists. Choose a new output path.", file=sys.stderr)
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
    return 2
