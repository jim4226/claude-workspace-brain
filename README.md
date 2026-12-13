# claude-workspace-brain

[![CI](https://img.shields.io/github/actions/workflow/status/jim4226/claude-workspace-brain/ci.yml?branch=main&label=CI)](https://github.com/jim4226/claude-workspace-brain/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)

One Markdown file (`WORKSPACE_BRAIN.md`) plus two [Claude Code](https://claude.com/claude-code) hooks that keep a project's working notes alive across context compaction and new sessions. A `SessionStart` hook loads the file into Claude's context; a `PreCompact` hook makes Claude write its in-flight state into the file before the context is compressed.

No dependencies beyond Python 3 (stdlib only). Optional extras: a linter, an HTML viewer, and an A/B eval harness.

<p align="center">
  <img src="docs/viewer-sample-dark.png" alt="The bundled HTML viewer rendering the synthetic sample brain: Active Focus, Active Threads and Decisions Log cards, with a synapse graph on the right" width="100%" />
  <br />
  <em>The bundled viewer (<code>template/brain-viewer.html</code>) rendering the synthetic sample brain in <code>eval/fixtures/sample_brain.md</code>.</em>
</p>

## Quickstart

Requires Python 3.8+ and git. Takes under a minute.

```bash
git clone https://github.com/jim4226/claude-workspace-brain.git
cd your-project                                   # the project you want to give a brain
bash /path/to/claude-workspace-brain/install.sh --yes
python3 .claude/scripts/brain_lint.py             # check the installed brain
```

Or as a one-liner from inside your project (clones the repo into `~/.cache/claude-workspace-brain` first):

```bash
curl -sSL https://raw.githubusercontent.com/jim4226/claude-workspace-brain/main/install.sh | bash -s -- --yes
```

On Windows (PowerShell), from your project:

```powershell
irm https://raw.githubusercontent.com/jim4226/claude-workspace-brain/main/install.ps1 | iex
```

The installer copies 10 files (about 36 KB) into the project and merges its hooks into any existing `.claude/settings.json` instead of overwriting it. Without `--force` it never overwrites a file that already exists, and re-running it is safe.

Installer options: `--target DIR` (default: current directory), `--force`, `--yes`, `--with-stop-hook` (opt-in Stop hook, see below), `--python CMD` (interpreter written into the hook commands; default `python` if it is on PATH, otherwise `python3`).

Then open the project in Claude Code. Run `/brain-init` to have Claude fill in the brain by asking you a few questions, or edit `WORKSPACE_BRAIN.md` by hand. From then on every session starts with the brain in context.

### What it looks like

Output from the installed hooks in a fresh project (trimmed). This is what Claude Code receives:

```text
$ echo '{"source":"startup"}' | python3 .claude/hooks/brain_session_start.py
## ===== WORKSPACE BRAIN (auto-loaded at SessionStart) =====
This is the curated, compaction-proof memory of the workspace.
Treat it as ground truth for current state, active threads, and decisions.
Update it via the Edit tool whenever something worth preserving happens.

# WORKSPACE BRAIN
> Auto-injected at session start. Updated before any context compaction.
...
## ===== END BRAIN — resume work =====

$ echo '{"trigger":"auto"}' | python3 .claude/hooks/brain_pre_compact.py
{"decision": "block", "reason": "Auto-compaction was paused once so you can preserve working state first. ..."}

$ echo '{"trigger":"auto"}' | python3 .claude/hooks/brain_pre_compact.py
$                                   # second time within 10 min: compaction is let through
```

## How it works

```mermaid
sequenceDiagram
    autonumber
    participant You
    participant S1 as Claude (session 1)
    participant Brain as WORKSPACE_BRAIN.md
    participant S2 as Claude (later session)

    You->>S1: "Let's work on X"
    Note over S1: context fills, auto-compaction is about to run
    S1->>S1: PreCompact hook blocks the compaction once
    S1->>Brain: Edit: write decisions, threads, key numbers
    Note over S1: compaction proceeds (lossy)
    You->>S2: open a new session
    Brain->>S2: SessionStart hook injects the brain
    S2->>You: picks up where session 1 left off
```

| Hook | Fires when | What it does |
|------|------------|--------------|
| `SessionStart` | New, resumed or post-compaction session | Prints `WORKSPACE_BRAIN.md` to stdout, which Claude Code adds to the context. After a compaction it also asks Claude to record anything the summary dropped. |
| `PreCompact` | Just before an **auto** compaction | Returns `{"decision": "block", "reason": ...}` once, so Claude gets a turn to update the brain; the next compaction within 10 minutes goes through. Manual `/compact` is never blocked, and any error lets compaction proceed. |
| `Stop` (opt-in) | Claude is about to end its turn | If the brain has not been touched for 30 minutes, blocks one stop and asks Claude to update it. Install with `--with-stop-hook`. |

Why block instead of printing a reminder: Claude Code only passes hook stdout to the model for `SessionStart` and `UserPromptSubmit`. For `PreCompact`, the block decision's `reason` is the only way to reach the model.

## What gets installed

```
your-project/
├── WORKSPACE_BRAIN.md                 # the brain: edit this
└── .claude/
    ├── settings.json                  # hook wiring (merged if you had one)
    ├── hooks/
    │   ├── brain_session_start.py     # injects the brain
    │   ├── brain_pre_compact.py       # asks for a flush before auto-compaction
    │   └── brain_stop.py              # opt-in, only wired with --with-stop-hook
    ├── commands/
    │   ├── brain.md                   # /brain          summarise or edit
    │   ├── brain-init.md              # /brain-init     scaffold from a short Q&A
    │   ├── brain-archive.md           # /brain-archive  move stale entries to an archive file
    │   └── brain-grade.md             # /brain-grade    AI quality review
    └── scripts/
        └── brain_lint.py              # static quality score
```

## The brain file

Seven sections, kept in this order (the linter checks for them):

| Section | Purpose | Good entry |
|---------|---------|------------|
| ACTIVE FOCUS | Current goal and sprint, one paragraph | "Shipping Stripe webhook signing by May 21 for compliance review" |
| ACTIVE THREADS | In-flight work, newest first | "(in-progress) Schema migration for `users.tier`, blocked on Eng meeting" |
| DECISIONS LOG | Decisions with the reason | "**2026-05-12**: switched from Memcached to Redis. Reason: Memcached lost data on staging restart" |
| SYNAPSES | Non-obvious cross-references | "Stripe webhook <-> `orders.fulfillment_state` enum: add value before deploying handler" |
| KEY NUMBERS | Stable facts asked about repeatedly | "Prod URL: api.example.com (eastus2, free tier 100k req/day)" |
| RECENT SESSIONS | One line per session; archive past ~10 | "**2026-05-20**: fixed CSP for blob: previews, deployed v3" |
| OPEN QUESTIONS | Unresolved items; delete when answered | "Is legal review needed before staging or only before prod?" |

Leave out anything already in `CLAUDE.md`, `git log` or the code. Full examples for other project types are in [`examples/`](examples/).

The linter warns above 16 KB; the `SessionStart` hook truncates injection at 32 KB (`BRAIN_MAX_KB`). `/brain-archive` moves old entries to `WORKSPACE_BRAIN_ARCHIVE.md`.

## Tools

### Linter

```bash
python3 .claude/scripts/brain_lint.py [path/to/WORKSPACE_BRAIN.md]
```

Scores six axes out of 100: required sections (20), size budget (20), `Last sync:` freshness within 14 days (20), section balance (15), share of decisions with a reason (15), thread hygiene (10). Always exits 0; it is advisory.

### `brain.py` CLI

Run from a project root that has a `WORKSPACE_BRAIN.md`; every subcommand accepts `--brain PATH`.

| Command | What it does |
|---------|--------------|
| `python3 /path/to/claude-workspace-brain/brain.py show` | Print the brain |
| `... brain.py copy` | Copy it to the clipboard (`clip`, `pbcopy`, or `xclip` / `wl-copy` / `xsel`) |
| `... brain.py lint` | Run the linter |
| `... brain.py serve` | Serve the HTML viewer on port 8765 and open it in a browser |
| `... brain.py eval` | Run the A/B eval harness (below) on this brain |

### HTML viewer

`python3 /path/to/claude-workspace-brain/brain.py serve` from your project (serves on `localhost:8765` and opens the viewer), or by hand:

```bash
cp /path/to/claude-workspace-brain/template/brain-viewer.html .
python3 -m http.server 8000
# open http://localhost:8000/brain-viewer.html?path=WORKSPACE_BRAIN.md&theme=dark
```

### Eval harness: does the brain help?

`eval/abtest.py` asks a model five brain-dependent questions (`eval/questions.json`) with and without the brain in the system prompt, and a judge model scores both answers 0-30. It needs the `anthropic` package and an API key:

```bash
cd claude-workspace-brain
python3 -m eval.abtest --dry-run          # no key needed: prints the prompts, makes no API calls
pip install anthropic
export ANTHROPIC_API_KEY=...              # your own key
python3 -m eval.abtest --runs 3 [--brain path/to/WORKSPACE_BRAIN.md]
```

Without `--brain` and with no `WORKSPACE_BRAIN.md` in the current directory, it uses the synthetic `eval/fixtures/sample_brain.md`. The author's recorded run on that fixture (Haiku 4.5 answering, Sonnet 4.6 judging, 15 pairs; not re-run for this README) scored a mean of 28.5/30 with the brain and 2.1/30 without, a delta of +26.40 (95% CI +24.98 to +27.82), 15 wins out of 15. On a synthetic brain with questions written to need it, a large gap is the expected result; run it on your own brain to see what it is worth there. More in [`eval/README.md`](eval/README.md).

## Configuration

| Env var | Default | Used by |
|---------|---------|---------|
| `BRAIN_FILE` | `WORKSPACE_BRAIN.md` | all hooks |
| `BRAIN_MAX_KB` | `32` | `SessionStart`: injection cap |
| `BRAIN_PRECOMPACT_TTL_MIN` | `10` | `PreCompact`: minutes before it will block again |
| `BRAIN_STOP_INTERVAL_MIN` | `30` | `Stop`: minutes of brain inactivity before it asks for a flush |
| `ABTEST_ANSWER_MODEL`, `ABTEST_JUDGE_MODEL` | Haiku / Sonnet | eval harness |

Set them in the environment Claude Code runs in, e.g. `BRAIN_MAX_KB=8 claude`.

## Use without Claude Code

The hooks only run in Claude Code, but the brain is a plain Markdown file. In claude.ai, upload `WORKSPACE_BRAIN.md` as [Project](https://claude.ai/projects) knowledge, or paste it at the start of a chat with `brain.py copy`. You lose the automatic flush before compaction and the slash commands (their prompts are in `template/.claude/commands/*.md` if you want to paste them by hand); the file format, linter, viewer and eval harness still work.

## Running the tests

```bash
cd claude-workspace-brain
python3 -m unittest discover -s tests -v
```

Eleven stdlib-only smoke tests: install into a temp directory, check every file lands, the hooks' output (including PreCompact's one-shot block), idempotent re-install, the linter and the CLI (including the viewer server). They take about a second. CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs a similar install-and-hooks smoke check on Linux, macOS and Windows with Python 3.8 and 3.11.

## Repository layout

```
_install.py, install.sh, install.ps1   installer (+ POSIX and PowerShell wrappers)
brain.py                               CLI: show, copy, lint, serve, eval
template/                              files copied into your project, plus brain-viewer.html
eval/                                  A/B harness, questions, synthetic sample brain
examples/                              brain files adapted for a research project and a web app
tests/                                 smoke tests
docs/                                  README screenshots
```

## Similar projects

| Project | Storage | External deps |
|---------|---------|---------------|
| claude-workspace-brain | One Markdown file | None |
| [ByteRover CLI](https://github.com/campfirein/byterover-cli) | Context tree | ByteRover CLI |
| [claude-memory-compiler](https://github.com/coleam00/claude-memory-compiler) | Knowledge articles, multiple files | Claude Agent SDK |
| [mem0 integration](https://mem0.ai/blog/claude-code-memory) | Mem0 vector DB | Mem0 service + API key |
| [MemU](https://memu.pro) | MemU cloud | MemU service + API key |

This one is hand-curated: you get a short file you can read and review in a PR, at the cost of keeping it tidy.

## FAQ

**I already have `.claude/settings.json`.** The installer merges its hook entries into yours and skips any that are already there.

**Can a team share it?** Yes: commit `.claude/` and `WORKSPACE_BRAIN.md`, and review brain edits like code.

**Does it send anything anywhere?** The hooks only read and print a local file. The brain goes into Claude's context like any other file Claude reads, so keep secrets out of it. The eval harness calls the Anthropic API only when you run it without `--dry-run`.

**Claude Code's own auto-memory?** That is per user and lives outside the repo; the brain is per project and committed. They complement each other.

## Contributing, security, licence

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CHANGELOG.md](CHANGELOG.md). MIT licence, see [LICENSE](LICENSE).

The PreCompact idea was discussed in [anthropics/claude-code#43733](https://github.com/anthropics/claude-code/issues/43733); the viewer's synapse graph is inspired by [Obsidian](https://obsidian.md/)'s graph view.
