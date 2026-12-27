# Changelog

All notable changes to this project will be documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning is
[SemVer](https://semver.org/).

## [Unreleased]

### Added
- Read the prior note from a local Git commit with `brain.py handoff --since-git HEAD`. The report records the resolved commit.
- Compare two project snapshots with `brain.py handoff --since`. Review missing and repeated ticket IDs with their line numbers in text, JSON or a standalone HTML report.
- Install `workspace-brain@jaron-tools` from this branch or a local clone.
- Replay a six-request direct invocation comparison and recheck the recorded answers against their grading patterns.
- Compare matched no-plugin responses, tool calls and recorded passes alongside a separate retrospective review of handoff content and format.

### Fixed
- Keep visible corrections after HTML comments in handoff reports and prevent fragments separated by comments from becoming a different ticket ID.
- Report an occupied or invalid viewer port and suggest `--port 0` instead of raising a traceback.
- Exclude template placeholders, indented examples and subsections from handoff reports. Initialization and updates now preserve real ticket IDs for comparison.
- Limit the loopback viewer to the selected note and viewer page.
- **Installer writes a working interpreter into the hooks.** Hook commands now
  use `python` only when it is on PATH, else `python3` (macOS and many Linux
  distros ship only `python3`, so `python ...` hooks silently failed there).
  Override with `--python <cmd>`. Re-runs stay idempotent across interpreters.
- **`curl ... | bash` no longer crashes** with `EOFError` at the confirmation
  prompt; the installer now aborts cleanly and the documented one-liner passes
  `--yes` (`| bash -s -- --yes`).
- **`brain.py eval` uses the brain in your current directory** instead of
  silently falling back to the bundled fixture.
- **`brain.py serve` opens a working viewer** when run from a project that
  does not contain the repo (the viewer URL used a `../` path and 404'd). The
  server now listens on `localhost` only.

### Added
- **`tests/test_smoke.py`** — stdlib `unittest` smoke tests (install, hooks,
  linter, CLI): `python -m unittest discover -s tests -v`.

### Changed
- **README** rewritten around a verified quickstart; screenshots replaced with
  ones of the viewer rendering the bundled synthetic `eval/fixtures/sample_brain.md`.
- **Hooks now actually reach the model.** Claude Code only injects hook *stdout*
  into context for `SessionStart` / `UserPromptSubmit`; `PreCompact` and `Stop`
  stdout go to the debug log only. The old hooks printed flush directives Claude
  never saw. They now use the supported decision channel
  (`{"decision": "block", "reason": ...}`):
  - **`PreCompact`** blocks an *auto* compaction once and instructs Claude to
    flush state into the brain, then lets compaction proceed. Guarded: manual
    `/compact` is never blocked, a short-TTL marker (kept in the OS temp dir,
    never the repo) makes the block one-shot, and any error fails open. Tunable
    via `BRAIN_PRECOMPACT_TTL_MIN` (default 10 min).
  - **`Stop`** (opt-in) blocks one stop to flush a stale brain, guarded by
    `stop_hook_active` so it can't loop.
- **`SessionStart` reconciles after compaction.** On the `compact` source it now
  re-injects the brain *and* asks Claude to record any in-flight state the
  summary dropped.
- **Installer ships `/brain-init` and `/brain-archive`.** They were documented
  but never copied (`_install.py` installed only `brain.md` + `brain-grade.md`).
  The template is now 10 files (was 8); CI verifies all 10 and the new hook
  behavior.
- **`eval/README.md`** now points at the shipped `eval/abtest.py` A/B harness
  instead of describing it as a "TODO".
- **CHANGELOG compare links** corrected through v0.2.1.

## [0.2.1] — 2026-05-23

### Added
- **`brain.py` unified CLI** — subcommands `show`, `copy`, `lint`, `serve`, `eval`.
  Enables non-Claude-Code workflows: copy your brain to clipboard (Windows
  `clip` / macOS `pbcopy` / Linux `xclip`/`wl-copy`/`xsel`) and paste into
  any AI chat.
- **README section: "Use with claude.ai (no Claude Code required)"** explaining
  two patterns: (A) upload `WORKSPACE_BRAIN.md` as claude.ai Project knowledge
  for persistent context across chats, (B) `brain copy` + manual paste for
  ad-hoc sessions. Also lists what's lost without hooks (no automatic flush)
  vs what's kept (file structure, linter, viewer, eval).

### Changed
- **README hero subtitle** now notes the claude.ai workflow alongside Claude Code.

## [0.2.0] — 2026-05-23

The "extraordinary first impression" pass.

### Added
- **`template/brain-viewer.html`** — self-contained interactive viewer with
  dark/light themes, animated force-directed synapse graph, section cards.
  Renders any `WORKSPACE_BRAIN.md` served over `python -m http.server`.
  Generic port of the viewer from the author's own project.
- **`eval/abtest.py`** — A/B harness using the Anthropic SDK. Asks Claude 5
  brain-dependent questions with/without the brain, judge model scores
  both blind 0-30, reports mean delta + 95% CI. Prompt caching cuts brain
  cost ~90%. `--dry-run` validates without API calls. Required:
  `pip install anthropic`, `ANTHROPIC_API_KEY`.
- **`/brain-init` slash command** — 6-question Q&A flow that scaffolds a
  personalized brain in 60 sec.
- **`/brain-archive` slash command** — auto-migrates stale completed
  threads + old sessions to `WORKSPACE_BRAIN_ARCHIVE.md`, with an approval
  gate before any edits.
- **`docs/brain-viewer-hero{,-dark}.png`** — hero screenshots of the viewer,
  embedded in README (replaced in Unreleased).
- **`CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`** — project meta files.
- **`.github/ISSUE_TEMPLATE/`** — bug + feature request templates.

### Changed
- **README** — new hero with two-line tagline naming the pain, embedded
  viewer screenshot, mermaid lifecycle diagram, 3-bullet differentiator
  callout, sharpened comparison table vs Cipher / mem0 / memory-compiler /
  MemU, real-usage callout with concrete numbers from the author's own project.
- **Brain viewer accepts `?theme=dark|light` URL param** to override the
  default light theme; useful for headless screenshots and embedded demos.

### Fixed
- `brain_lint.py` no longer crashes on emoji in section titles (UTF-8
  stdout reconfigure).

## [0.1.0] — 2026-05-23

Initial public release.

### Added
- `SessionStart` hook (`brain_session_start.py`) — injects
  `WORKSPACE_BRAIN.md` at session start.
- `PreCompact` hook (`brain_pre_compact.py`) — directs Claude to flush
  state before context compaction.
- Optional `Stop` hook (`brain_stop.py`) — opportunistic flush between
  compactions, off by default.
- `/brain` and `/brain-grade` slash commands.
- `brain_lint.py` — 6-axis static quality scorer (100 pts), zero deps.
- Cross-platform installer (`install.sh`, `install.ps1`) with idempotent
  settings.json merging.
- Generic `WORKSPACE_BRAIN.md` template + research / web-app examples.
- CI smoke test workflow targeting Linux / macOS / Windows × Python 3.8 / 3.11.

[Unreleased]: https://github.com/jim4226/claude-workspace-brain/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/jim4226/claude-workspace-brain/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/jim4226/claude-workspace-brain/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jim4226/claude-workspace-brain/releases/tag/v0.1.0
