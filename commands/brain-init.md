---
description: Start a local project handoff without overwriting existing notes.
disable-model-invocation: true
---

Use `$ARGUMENTS` as the user's initial description. If `WORKSPACE_BRAIN.md` already exists in this project, leave it intact and suggest `/workspace-brain:brain`. Otherwise ask together for missing essentials: the goal, current task and status, a decision and its reason, and the open question. Do not include secrets.

Write a new `WORKSPACE_BRAIN.md` in the project root with a title, today's Last sync date and these level-two headings in order: ACTIVE FOCUS, ACTIVE THREADS, DECISIONS LOG, SYNAPSES, KEY NUMBERS, RECENT SESSIONS, OPEN QUESTIONS. Use one bullet per item. Write each thread on one unindented line as `- (status) ID description`. Keep the user's exact ticket ID (for example `#418` or `JOB-27`) immediately after the status. Omit the ID when the user has none. Never invent or copy an example ticket. Include a date and reason on every decision. Leave unknown sections empty. Tell the user which details still need confirmation.
