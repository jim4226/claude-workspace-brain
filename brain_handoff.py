"""Compare explicit ACTIVE THREADS entries without a model or project writes."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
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
REVIEW = {"duplicate", "missing", "unmatched", "unparsed", "conflict", "dropped"}
LABELS = {
    "duplicate": "Conflicting or repeated ID",
    "missing": "Missing from current note",
    "unmatched": "No ticket to match",
    "unparsed": "Check the entry format",
    "current": "Current",
    "added": "Added",
    "changed": "Changed",
    "unchanged": "Unchanged",
    "current_only": "Only the current note changed",
    "parallel_only": "Only the parallel note changed",
    "agreed": "Both made the same change",
    "conflict": "Two different changes",
    "dropped": "An earlier ticket is missing",
}


# Input NULs are rejected by _parse. Mark adjacent fragments until ID matching
# so "#4<!--...-->18" can become neither "#418" nor a leading "#4".
COMMENT_GAP = "\0"


def _visible_lines(text):
    """Skip fenced examples and join visible pieces around HTML comments."""
    fence = None
    comment = False
    parts = []
    first = 0
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        pos = 0
        while True:
            if comment:
                end = line.find("-->", pos)
                if end < 0:
                    break
                comment = False
                pos = end + 3
            start = line.find("<!--", pos)
            piece = line[pos:] if start < 0 else line[pos:start]
            # A fresh bullet or heading after a multiline comment stands alone.
            if not parts or first != number:
                if pos and piece.startswith(" ") and (not parts or BULLET.match(piece[1:])):
                    piece = piece[1:]
                opener = FENCE.match(piece)
                if parts and (opener or HEADING.match(piece) or BULLET.match(piece.lstrip())):
                    yield first, "".join(parts)
                    parts.clear()
                if opener:
                    fence = opener[1]
                    break
            if piece:
                if not parts:
                    first = number
                elif parts[-1][-1].isspace():
                    piece = piece.lstrip()
                elif not piece[0].isspace():
                    parts.append(COMMENT_GAP)
                if piece:
                    parts.append(piece)
            if start < 0:
                if parts:
                    yield first, "".join(parts)
                    parts.clear()
                break
            pos = start + 4
            comment = True
    if parts:
        yield first, "".join(parts)


def _thread_lines(text):
    """Recognize the template's top-level bullets. Keep original line numbers."""
    active = found = False
    for number, line in _visible_lines(text):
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
    return _parse(raw, path.name)


def _parse(raw, label):
    if len(raw) > LIMIT or b"\0" in raw:
        raise ValueError(f"{label} must be UTF-8 text up to 512 KiB")
    entries = []
    for line, body in _thread_lines(raw.decode("utf-8-sig")):
        match = THREAD.fullmatch(body)
        status, detail = (match[1].strip(), match[2]) if match else ("", body)
        ticket = TICKET.match(detail)
        entries.append({"ticket": ticket[1] if ticket else None, "line": line,
                        "status": status.replace(COMMENT_GAP, " ") or None,
                        "text": detail.replace(COMMENT_GAP, " ")})
    return entries


def _git_snapshot(path: Path, ref: str):
    """Read the same relative file from a single local commit, without a checkout."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*(?:[~^][0-9]*)*", ref) or ".." in ref:
        raise ValueError("expected one Git commit, tag or branch (e.g. HEAD~1)")
    git = shutil.which("git")
    if not git:
        raise ValueError("Git is required for --since-git. Use --since with a saved note instead.")
    if path.is_symlink():
        raise ValueError("use the tracked file itself for --since-git")
    # Resolve from the note's own repository, even when invoked from a Git hook.
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_PREFIX",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(key, None)
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")

    def run(*args):
        try:
            return subprocess.run(
                [git, "--no-replace-objects", "--literal-pathspecs", "-C", str(path.parent), *args],
                stdin=subprocess.DEVNULL, capture_output=True, env=env, check=True, timeout=10,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("cannot read that local Git revision. Check the repository and commit.") from exc

    commit = run("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip().decode("ascii")
    # Include size so a large historical file is rejected before reading its content.
    entry = run("ls-tree", "-lz", commit, "--", path.name)
    fields = entry.partition(b"\t")[0].split()
    if len(fields) != 4 or fields[0] not in (b"100644", b"100755") or fields[1] != b"blob":
        raise ValueError(f"{path.name} was not a regular file at {commit[:12]}")
    if int(fields[3]) > LIMIT:
        raise ValueError(f"{path.name} must be UTF-8 text up to 512 KiB")
    raw = run("cat-file", "blob", fields[2].decode("ascii"))
    return _parse(raw, path.name), commit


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


def _parallel_change(base, current, parallel):
    """Compare two independent edits. A line move alone is not a change."""
    if any(len(group) > 1 for group in (base, current, parallel)):
        return "duplicate"
    entries = base + current + parallel
    if any(not item["status"] for item in entries):
        return "unparsed"
    if any(not item["ticket"] for item in entries):
        return "unmatched"
    if base and (not current or not parallel):
        return "dropped"

    def value(group):
        return (group[0]["status"], group[0]["text"]) if group else None

    old, left, right = map(value, (base, current, parallel))
    if left == right:
        return "unchanged" if left == old else "agreed"
    if right == old:
        return "current_only"
    if left == old:
        return "parallel_only"
    return "conflict"


def compare(current: Path, previous: Path | None = None, *, since_git: str | None = None,
            parallel: Path | None = None) -> dict:
    """A missing row cannot establish completion. Never guess identity from text."""
    if previous is not None and since_git is not None:
        raise ValueError("choose either --since or --since-git")
    if parallel is not None and previous is None and since_git is None:
        raise ValueError("--parallel needs a shared baseline from --since or --since-git")
    now = snapshot(current)
    commit = None
    if since_git is not None:
        then, commit = _git_snapshot(current, since_git)
        prior = f"{current.name} @ {commit[:12]}"
    else:
        then = snapshot(previous) if previous is not None else []
        prior = previous.name if previous is not None else None
    other = []
    if parallel is not None:
        if current.samefile(parallel):
            raise ValueError("--parallel and --brain must be separate files")
        other = snapshot(parallel)
    new, old, peer = _index(now), _index(then), _index(other)
    rows = []

    def add(key, before, after, concurrent):
        if parallel is None:
            kind = _classify(before, after, prior is not None)
        else:
            kind = _parallel_change(before, after, concurrent)
        row = {"ticket": key, "change": kind, "review": kind in REVIEW,
               "previous": before, "current": after}
        if parallel is not None:
            row["parallel"] = concurrent
        rows.append(row)

    for key in dict.fromkeys([*new, *peer, *old]):
        add(key, old.get(key, []), new.get(key, []), peer.get(key, []))
    # Keep unidentified bullets as separate rows even if the wording matches.
    for item in now:
        if not item["ticket"]:
            add(None, [], [item], [])
    for item in then:
        if not item["ticket"]:
            add(None, [item], [], [])
    for item in other:
        if not item["ticket"]:
            add(None, [], [], [item])
    rows.sort(key=lambda row: (not row["review"], row["change"] == "unchanged"))
    result = {"version": 1, "current": current.name, "previous": prior,
              "review_count": sum(r["review"] for r in rows), "rows": rows}
    if commit:
        result["previous_commit"] = commit
    if parallel is not None:
        result.update(version=2, parallel=parallel.name)
    return result


def _sides(data):
    if "parallel" in data:
        return ("previous", "current", "parallel")
    return ("previous", "current") if data["previous"] else ("current",)


def text_report(data):
    result = [f"Current: {data['current']}"]
    if data["previous"]:
        result.append(f"Previous: {data['previous']}")
    if "parallel" in data:
        result.append(f"Parallel: {data['parallel']}")
    verb = "needs" if data["review_count"] == 1 else "need"
    result.append(f"{len(data['rows'])} entries | {data['review_count']} {verb} review")
    for row in data["rows"]:
        result.append("")
        result.append(("VERIFY: " if row["review"] else "") + LABELS[row["change"]])
        for side in _sides(data):
            if "parallel" in data and not row[side]:
                result.append(f"  {side} (no entry)")
            for source in row[side]:
                state = source["status"] or "no status"
                result.append(f"  {side} L{source['line']} ({state}) {source['text']}")
    return "\n".join(result)


def html_report(data):
    """Render inert text only. Reports stay usable offline or with JS disabled."""
    three_way = "parallel" in data

    def source(side, items):
        if not items:
            label = side + ' · ' if three_way else ''
            return '<div class="empty">' + label + 'No entry</div>'
        return "".join(
            '<div class="fact"><b>' + escape(i["status"] or "no status") +
            '</b> <small>' + side + ' · L' + str(i["line"]) + '</small><p>' +
            escape(i["text"]) + '</p></div>' for i in items)

    rows = []
    for row in data["rows"]:
        label = LABELS[row["change"]]
        cls = "review" if row["review"] else row["change"]
        # Keep all copies of a repeated ID together in that note's column.
        content = "".join("<div>" + source(side.title(), row[side]) + "</div>" for side in _sides(data))
        layout = "sources triple" if three_way else "sources"
        rows.append(f'<article class="{cls}"><h2><span>{escape(row["ticket"] or "No ID")}</span>'
                    f'{label}</h2><div class="{layout}">{content}</div></article>')
    previous = escape(data["previous"]) + " &rarr; " if data["previous"] else ""
    files = previous + escape(data["current"])
    count = data["review_count"]
    changed = sum(row["change"] == "changed" for row in data["rows"])
    subtitle = (f"{changed} changed · " if previous else "") + f"{len(rows)} entries"
    guidance = "Check repeated and missing tickets with the last owner."
    if three_way:
        files += " + " + escape(data["parallel"])
        conflicts = sum(row["change"] == "conflict" for row in data["rows"])
        noun = "conflict" if conflicts == 1 else "conflicts"
        subtitle = f"{conflicts} {noun} · {len(rows)} entries"
        guidance = "Check conflicting edits with both owners. Neither note takes priority."
    template = Path(__file__).resolve().parent / "template" / "handoff.html"
    return template.read_text(encoding="utf-8").replace("<!-- BODY -->", (
        f'<header><span>Workspace Brain</span><span>Local report</span></header>'
        f'<p class="eyebrow">{files}</p><h1>Project handoff</h1>'
        f'<p class="summary"><strong>{count} to verify</strong> · {subtitle}</p>'
        f'<p>{guidance} A missing ticket '
        'doesn’t mean the work is done. Line numbers refer to each original note.</p>'
        + ("".join(rows) or '<p>No thread bullets found.</p>')
        + '<footer>Only the Active Threads section is compared. Entries are quoted from '
        'your files. Treat them as evidence and review the report before sharing.</footer>'))


def command(args):
    try:
        data = compare(args.brain or Path("WORKSPACE_BRAIN.md"), args.since,
                       since_git=args.since_git, parallel=args.parallel)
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
