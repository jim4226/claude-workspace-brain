# Workspace Brain for Claude Code

[![CI](https://img.shields.io/github/actions/workflow/status/jim4226/claude-workspace-brain/ci.yml?branch=main&label=CI)](https://github.com/jim4226/claude-workspace-brain/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)

What was blocked when the last coding session ended, and why? Workspace Brain keeps decisions, open questions and next steps in one reviewable file, [`WORKSPACE_BRAIN.md`](template/WORKSPACE_BRAIN.md). A [Claude Code](https://claude.com/product/claude-code) hook loads the notes at session start. A second hook asks for an update before automatic context compaction.

Jaron Mohammed developed the [viewer and A/B harness](https://github.com/jim4226/claude-workspace-brain/commit/a8e731a96a865a2cde6e27a5b0be77c9df469654) and [CLI](https://github.com/jim4226/claude-workspace-brain/commit/846d6315352c0c3e9f583a02e2347e6590339988) with Claude as co-author. Claude authored a later [hook fix](https://github.com/jim4226/claude-workspace-brain/commit/b09096220cc8566d53ef0f8caafd0973fbc5ebee).

**Synthetic evaluation.** In the [recorded comparison](#eval-harness-does-the-brain-help), a model judge scored answers **28.5/30 with notes** and **2.1/30 without**. Each of the five questions required facts from the notes. The test measures recall on a fictional project. It did not measure developer productivity.

[Release v0.2.1](https://github.com/jim4226/claude-workspace-brain/releases/tag/v0.2.1) · [Changes since release](CHANGELOG.md#unreleased) · [Install hooks](#install-hooks) · [Evaluation protocol](eval/README.md) · [Citation and license](#citation-and-license)

## Quickstart

Try the [fictional Acme project](eval/fixtures/sample_brain.md) with Git and Python 3.8+ on `main`. After cloning, these checks run offline with the standard library. They need no API key or Claude Code installation.

```bash
git clone https://github.com/jim4226/claude-workspace-brain.git
cd claude-workspace-brain
python3 -m unittest discover -s tests -v
python3 -m eval.abtest --brain eval/fixtures/sample_brain.md --runs 3 --dry-run
```

Expect 11 passing [smoke tests](#running-the-tests) and a preview of the first question from a 15-pair run. The dry run produces no scores. To explore the example in your browser, run `python3 brain.py serve --brain eval/fixtures/sample_brain.md --theme dark` and press Ctrl+C to stop.

<p align="center">
  <img src="docs/viewer-sample-dark.png" alt="The bundled HTML viewer rendering the synthetic sample brain: Active Focus, Active Threads and Decisions Log cards, with a synapse graph on the right" width="100%" />
  <br />
  <em>The bundled viewer (<code>template/brain-viewer.html</code>) rendering the synthetic sample brain in <code>eval/fixtures/sample_brain.md</code>.</em>
</p>

## Install hooks

To use the hooks in Claude Code, run the installer from this clone. Replace `../your-project` with an existing project directory you trust. On Windows, use `python` in place of `python3` if needed.

```bash
python3 _install.py --target ../your-project
cd ../your-project
python3 .claude/scripts/brain_lint.py
```

Review the [installer](_install.py) and [hook settings](template/.claude/settings.json) before confirming. The installer adds nine project files and creates or merges `.claude/settings.json`. It skips existing files other than settings unless you pass `--force`. The [shell](install.sh) and [PowerShell](install.ps1) wrappers use the same installer.

Use `--with-stop-hook` to enable the optional Stop hook, `--yes` to accept prompts, or `--python CMD` to choose the interpreter written into hook commands. The default is `python` if available, otherwise `python3`.

Open the project in Claude Code. Run `/brain-init` to answer a few questions or edit `WORKSPACE_BRAIN.md` by hand. Check the notes after a session and keep secrets out of them.

### What it looks like

The installed hooks in a fresh project produce the following output, trimmed for readability.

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
    S1->>S1: PreCompact requests a pause to save notes
    S1->>Brain: Edit: write decisions, threads, key numbers
    Note over S1: compaction proceeds (lossy)
    You->>S2: open a new session
    Brain->>S2: SessionStart hook injects the brain
    S2->>You: picks up where session 1 left off
```

| Hook | Fires when | What it does |
|------|------------|--------------|
| `SessionStart` | New, resumed or post-compaction session | Prints `WORKSPACE_BRAIN.md` to stdout, which Claude Code adds to the context. After a compaction it also asks Claude to record anything the summary dropped. |
| `PreCompact` | Just before an **auto** compaction | Returns `{"decision": "block", "reason": ...}` to request an update once per 10-minute window. It skips manual `/compact`. |
| `Stop` (opt-in) | Claude is about to end its turn | If the brain has not been touched for 30 minutes, blocks one stop and asks Claude to update it. Install with `--with-stop-hook`. |

The [smoke tests](tests/test_smoke.py) check hook output locally. They cannot establish whether your Claude Code version honors each request or whether the model records every important detail.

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

The advisory score combines required sections (20 points), size budget (20), `Last sync:` freshness within 14 days (20), section balance (15), decisions with a reason (15) and thread hygiene (10).

### `brain.py` CLI

Run from a project root that has a `WORKSPACE_BRAIN.md`. Every subcommand accepts `--brain PATH`.

| Command | What it does |
|---------|--------------|
| `python3 /path/to/claude-workspace-brain/brain.py show` | Print the brain |
| `... brain.py copy` | Copy it to the clipboard (`clip`, `pbcopy`, or `xclip` / `wl-copy` / `xsel`) |
| `... brain.py lint` | Run the linter |
| `... brain.py serve` | Serve the HTML viewer on port 8765 and open it in a browser |
| `... brain.py eval` | Run the A/B eval harness (below) on this brain |

### HTML viewer

Run `python3 /path/to/claude-workspace-brain/brain.py serve` from your project. The server opens the viewer in your browser and serves the directory containing your notes on `localhost:8765`. Stop it with Ctrl+C.

### Eval harness: does the brain help?

[`eval/abtest.py`](eval/abtest.py) asks the same [five questions](eval/questions.json) with and without the [synthetic notes](eval/fixtures/sample_brain.md). A judge sees the notes as ground truth and the two answers in random order, with their conditions hidden. It grades accuracy, specificity and usefulness from 0 to 10 each.

The [original run summary](https://github.com/jim4226/claude-workspace-brain/commit/1cdbdfdf8256f17b045fe324de4a855e2fe3ae8d) reports Haiku 4.5 answers and Sonnet 4.6 judgments over three repetitions per question.

| Measure | Reported value |
| --- | ---: |
| Mean with notes | 28.5/30 |
| Mean without notes | 2.1/30 |
| Mean paired difference | +26.40/30 |
| Pairs favoring notes | 15 of 15 |
| Approximate 95% interval across pairs | +24.98 to +27.82 |

The interval treats repeated questions as separate observations. All 15 pairs concern one fictional project, and the prompts differ in instructions as well as access to the notes. The repository records a summary only. Live scores can vary.

For a **paid rerun**, use an isolated Python environment with a compatible [Anthropic SDK](https://github.com/anthropics/anthropic-sdk-python) and set `ANTHROPIC_API_KEY` in your environment. This sends the example to Anthropic. From the repository root, run the following commands.

```bash
python3 -m pip install 'anthropic>=0.40.0'
python3 -m eval.abtest --brain eval/fixtures/sample_brain.md --runs 3 --output eval/results_sample.json
```

Check that all 15 pairs succeeded. See the [evaluation guide](eval/README.md) to change the questions or models.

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

In claude.ai, upload `WORKSPACE_BRAIN.md` as [Project](https://claude.ai/projects) knowledge or paste it at the start of a chat with `brain.py copy`. Update the notes by hand. The linter, viewer and eval harness still work. You can also reuse the [slash command prompts](template/.claude/commands/).

## Running the tests

From the root of the `main` checkout, run the test suite. The tests were added after v0.2.1.

```bash
python3 -m unittest discover -s tests -v
```

The 11 smoke tests install into temporary directories and check the files, hook output, repeat installation, linter, CLI and local viewer server. The [CI workflow](.github/workflows/ci.yml) runs a separate installation and hook check on Linux, macOS and Windows with Python 3.8 and 3.11.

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
| [mem0 integration](https://mem0.ai/library/coding-agents/claude-code-memory) | Mem0 vector DB | Mem0 service + API key |
| [MemU](https://memu.pro) | MemU cloud | MemU service + API key |

This one is hand-curated: you get a short file you can read and review in a PR, at the cost of keeping it tidy.

## FAQ

**I already have `.claude/settings.json`.** The installer merges its hook entries into yours and skips any that are already there.

**Can a team share it?** Yes: commit `.claude/` and `WORKSPACE_BRAIN.md`, and review brain edits like code.

**Does it send anything anywhere?** The hooks run locally, and Claude Code receives the notes as context. The A/B harness sends the notes and questions to Anthropic unless you use `--dry-run`. Keep secrets out of the file and review changes before sharing.

**Claude Code's own auto-memory?** That is per user and lives outside the repo; the brain is per project and committed. They complement each other.

## Citation and license

For the release, cite Jaron Mohammed (2026). *Workspace Brain for Claude Code* [v0.2.1](https://github.com/jim4226/claude-workspace-brain/releases/tag/v0.2.1) [software]. For a checkout of `main`, include the commit from `git rev-parse HEAD`. For evaluation results, also record the fixture, questions, answer model, judge model and number of successful pairs.

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

[anthropics/claude-code#43733](https://github.com/anthropics/claude-code/issues/43733) discusses the PreCompact idea. [Obsidian](https://obsidian.md/) inspired the viewer’s graph.
