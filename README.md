# Workspace Brain for Claude Code

[![CI](https://img.shields.io/github/actions/workflow/status/jim4226/claude-workspace-brain/ci.yml?branch=main&label=CI)](https://github.com/jim4226/claude-workspace-brain/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)

**Which ticket can you safely pick up after a week away?** Yesterday's note says the printer is waiting for a template. Today's note says the template arrived. The print test is still open. Meanwhile the scanner is listed as both calibrated and blocked.

Workspace Brain gives you two ways to catch that before you brief a teammate. Compare the two Markdown files locally for a line-by-line record. Ask the Claude Code Skill to reconcile newer information with the record.

[Try the interactive shift handoff](https://jim4226.github.io/jim4226/workspace-brain/) · [Compare files](#quickstart) · [Install the plugin](#try-the-plugin-in-claude-code) · [Check the model's answers](eval/evidence/handoff-retest.md) · [Original study](eval/evidence/README.md)

## Quickstart

Run a handoff on the two fictional shifts. You need only Git and Python 3.8+. On Windows, substitute `python` for `python3`.

```bash
git clone --branch feat/parallel-handoff-review https://github.com/jim4226/claude-workspace-brain.git
cd claude-workspace-brain
python3 brain.py handoff --since examples/shift-start.md --brain examples/shift-end.md
python3 brain.py handoff --since examples/shift-start.md --brain examples/shift-end.md --format html --out shift.html
```

Open `shift.html`. **WH-85** appears twice with contradictory statuses. **WH-91** disappeared. Check both with the last owner before closing them. Nothing is sent to a model.

<img src="docs/shift-review.png" alt="Two source lines for one disputed ticket and a missing ticket flagged for review" width="760" />

### Use it on your own project

Keep one unindented bullet per task directly under `## ACTIVE THREADS`. Start with a status and a stable ID such as `#418` or `WH-72`.

```md
## ACTIVE THREADS
- (ready to test) WH-72 The template arrived. Run the print test.
- (blocked) #418 Waiting for a release signature.
```

`brain.py handoff` reads `WORKSPACE_BRAIN.md` in the current directory. `--since old.md` supplies an earlier snapshot of the same project. The comparison matches leading IDs only. Duplicate IDs, missing rows, unparseable bullets and unmatched descriptions need a person to check them. A single-file snapshot can show a task without an ID. The parser uses a narrow Markdown convention. It cannot infer approvals or reconcile free-form prose. Use one line per task. Indented bullets and examples in HTML comments or fenced code are excluded. The next heading of any level ends the list. Store each note as UTF-8 up to 512 KiB.

Use `--format json` to process the results. `--check` exits 1 for items needing review or an empty report. Input and output errors exit 2. `--out` only creates new files. The outputs include verbatim entry text, which may be sensitive. Inspect them before sharing.

### Compare with a Git commit

If you already track a project note, use the version in Git as your baseline. Try it from this clone without creating a second file.

```bash
python3 brain.py handoff --brain examples/shift-end.md --since-git HEAD
```

That example still flags the duplicate WH-85 even when both snapshots are identical. For a real handoff, run `python3 /path/to/brain.py handoff --since-git HEAD --check` in your project. It compares the **working file** (including unstaged edits) with the last committed version. To compare a branch with its base, use a locally available commit, branch or tag in place of `HEAD`. The report identifies the baseline by commit. JSON also includes the full `previous_commit`.

The file must exist at the same path in the selected commit. For a renamed or untracked note, use `--since` with the earlier file. Neither mode changes the index or checks out files. Keep private notes local.

### Did two people change the same ticket?

Two agents can each pass a handoff check and still disagree. In this synthetic shift, both started from [the same note](examples/shift-start.md). The warehouse reports a successful scanner calibration. The office says it failed.

```bash
python3 brain.py handoff --since examples/shift-start.md --brain examples/shift-warehouse.md --parallel examples/shift-office.md --check
```

The command exits **1**. Only WH-85 needs review. Both agents made the same change to WH-72, only the office changed WH-91 and added WH-98, and neither changed #418. Add `--format html --out review.html` to see the three originals side by side. The report never merges or updates a note.

For your own notes, supply the **common starting point** with `--since` or `--since-git` and two separate files with `--brain` and `--parallel`. The Git baseline uses the tracked path of `--brain`. You decide which revision both copies started from. This check has no way to infer ancestry or which report is true.

With `--parallel`, `--format json` returns version 2. Each row includes `previous`, `current` and `parallel` source arrays. The original one- and two-file reports remain version 1.

| Change | Meaning | Needs review |
| --- | --- | --- |
| `conflict` | Both changed the same ID differently, including different new entries. | Yes |
| `dropped` | An earlier ID disappeared from either or both copies. | Yes |
| `duplicate`, `unparsed`, `unmatched` | Repeated ID within a note, missing status or no exact ID. | Yes |
| `current_only`, `parallel_only` | One side changed or added the ticket. | No |
| `agreed`, `unchanged` | Both made the same edit or neither changed it. | No |

An edit means the visible status or description changed. Moving a line has no effect. `--check` also stops on an empty report. A clean result means the recorded edits are consistent. Verify actual completion separately.

### Try the plugin in Claude Code

Review [the hooks](hooks/hooks.json) and [the Python handler](hooks/workspace.py) first. In a trusted project, load the checkout for a single session.

```bash
claude --plugin-dir /absolute/path/to/claude-workspace-brain
```

For persistent installation from this branch, add its marketplace and install the plugin. Use an absolute path to the clone in place of the repository reference to install locally.

```text
/plugin marketplace add jim4226/claude-workspace-brain#feat/parallel-handoff-review
/plugin install workspace-brain@jaron-tools
/reload-plugins
```

**Call the Skill directly for important handoffs.** In one local Qwen3-4B run on plugin 0.4.0, the same six synthetic handoffs passed in 5/6 cases with the direct command and 1/6 as ordinary requests. Two additional passes were format corrections. The [side-by-side report](eval/evidence/handoff-retest.md) shows the mistakes. This was a small exploratory test using Claude Code with a local model. Normal model usage may incur charges.

Try a self-contained example in the session.

```text
/workspace-brain:handoff Yesterday job R-41 was blocked on a template. The template arrived this morning. A print test is still pending. What should the next shift check first?
```

| Command | Purpose |
| --- | --- |
| [/workspace-brain:handoff](skills/handoff/SKILL.md) | Reconcile the note with the latest update and suggest one check. Designed for read-only use. |
| [/workspace-brain:brain-init](commands/brain-init.md) | Set up a new project note. |
| [/workspace-brain:brain](commands/brain.md) | Review project state or make a requested update. |
| [/workspace-brain:brain-grade](commands/brain-grade.md) | Inspect stale or conflicting entries. |
| [/workspace-brain:brain-archive](commands/brain-archive.md) | Preview older items and ask before moving them. |

**What gets shared.** The plugin hook passes a regular UTF-8 `WORKSPACE_BRAIN.md` file in the project root to Claude Code at session start, up to 32 KiB. Content enters the model context. Use only trusted projects and exclude secrets. Larger files produce a notice. Missing notes do nothing. The optional pre-compaction reminder requires `WORKSPACE_BRAIN_PAUSE=1`. It uses the original one-shot guard. The hooks do not write project notes.

Use either this plugin or the older installer in a project to avoid double loading. The unprefixed commands, optional Stop hook and installer settings below apply to the legacy workflow. The CLI and web viewer work independently. For the [fictional Acme project](eval/fixtures/sample_brain.md), run `python3 brain.py serve --brain eval/fixtures/sample_brain.md --theme dark` and press Ctrl+C to stop.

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
| `... brain.py handoff --since previous.md` | Compare active tickets with source lines |
| `... brain.py handoff --since-git HEAD` | Review local edits against the committed note |
| `... brain.py serve` | Open the viewer on port 8765. Use `--port 0` to find a free port. |
| `... brain.py eval` | Run the A/B eval harness (below) on this brain |

### Replay the evidence

```bash
python3 -m unittest discover -s tests -v
python3 -m eval.audit
python3 -m eval.handoff_cases
python3 -m eval.demo
```

Open `eval/results/direct-review.html` to compare the six handoffs, or `eval/results/handoff.html` to inspect the original study. On 40 synthetic questions in four answer orders, local Qwen3-4B scored **147/160 with structured notes, 147/160 with the same facts in prose and 118/160 with the latest update alone**. The [original report](eval/evidence/README.md) shows where the two full contexts disagreed.

### HTML viewer

Run `python3 /path/to/claude-workspace-brain/brain.py serve` from your project. The server opens your browser and serves only the viewer and the selected note on `127.0.0.1:8765`. Pass `--no-browser` to print the URL instead. Stop it with Ctrl+C.

### Eval harness: does the brain help?

The [matched comparison and plugin checks](eval/evidence/README.md) address a limitation in the original comparison below. The original test measured access to project history. Only one side had the information needed to answer.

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

## Installer configuration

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

Run the test suite from the directory containing this README.

```bash
python3 -m unittest discover -s tests -v
```

The plugin tests check note handling, missing data, matched inputs, answer rotation and saved scores. The 11 original smoke tests install into temporary directories and check the files, hook output, repeat installation, linter, CLI and local viewer server. The [CI workflow](.github/workflows/ci.yml) runs a separate installation and hook check on Linux, macOS and Windows with Python 3.8 and 3.11.

## Repository layout

```
_install.py, install.sh, install.ps1   installer (+ POSIX and PowerShell wrappers)
brain.py                               CLI: show, copy, lint, serve, eval
template/                              files copied into your project, plus brain-viewer.html
eval/                                  A/B harness, questions, synthetic sample brain
examples/                              brain files adapted for a research project and a web app
skills/handoff/, hooks/, commands/      Claude Code plugin behavior
evals/, skill-smoke/, slash-checks/     Claude Code plugin eval cases
eval/evidence/                          local results, paired outputs and method
tests/                                 offline regression tests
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

Jaron Mohammed developed the [viewer and original A/B harness](https://github.com/jim4226/claude-workspace-brain/commit/a8e731a96a865a2cde6e27a5b0be77c9df469654) and [CLI](https://github.com/jim4226/claude-workspace-brain/commit/846d6315352c0c3e9f583a02e2347e6590339988) with Claude as co-author. Claude authored a later [hook fix](https://github.com/jim4226/claude-workspace-brain/commit/b09096220cc8566d53ef0f8caafd0973fbc5ebee). Codex assisted with the plugin, synthetic cases, comparison, replay and documentation on this branch.

For the release, cite Jaron Mohammed (2026). *Workspace Brain for Claude Code* [v0.2.1](https://github.com/jim4226/claude-workspace-brain/releases/tag/v0.2.1) [software]. For a source checkout, include the commit from `git rev-parse HEAD`. For evaluation results, also record the fixture, questions, answer model, judge model and number of successful pairs.

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

[anthropics/claude-code#43733](https://github.com/anthropics/claude-code/issues/43733) discusses the PreCompact idea. [Obsidian](https://obsidian.md/) inspired the viewer’s graph.
