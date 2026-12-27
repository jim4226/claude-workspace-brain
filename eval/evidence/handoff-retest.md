# Does the handoff Skill need to be called explicitly?

A release was cancelled. With the plugin installed, the local model described it as *rescheduled*. When the same question started with `/workspace-brain:handoff`, the response said *cancelled* and left the new date unknown.

![Recorded answers side by side for SE-402](../../docs/direct-comparison.png)

**Try it offline.** Run `python -m eval.handoff_cases` and open `eval/results/direct-review.html`.
Compare each answer with the question, the available notes, the recorded checks and the [retrospective review](#what-was-right-even-when-a-check-failed).
The report includes the matched no-plugin responses and shows the two unrelated controls separately.
No model or credentials are required.

## What was held fixed

The [transfer set](../../transfer-checks) was [committed before editing the Skill](https://github.com/jim4226/claude-workspace-brain/commit/d3e20c1). Six handoffs and two unrelated controls cover a new set of tasks. The [revision](https://github.com/jim4226/claude-workspace-brain/commit/9556737) shortened the instructions, clarified which requests to handle, and changed the startup message. These runs used Claude Code 2.1.358 with a local quantized Qwen3-4B-Instruct-2507 model. No hosted Claude model was evaluated.

| Test | Earlier plugin | Revised plugin | No plugin, revised run |
| --- | ---: | ---: | ---: |
| Original suite including two controls | [8/10](plugin-paired.json) | [9/10](paired-v4.json) | [6/10](paired-v4.json) |
| New suite including two controls | [2/8](transfer-before.json) | [2/8](transfer-after.json) | [2/8](transfer-after.json) |
| Explicit request for a Skill tool call and the right answer | [2/3](skill-explicit.json) | [2/3](skill-v4.json) | — |
| Original slash commands | [4/6](slash.json) | [5/6](slash-v4.json) | — |

The original suite saw a matching Skill call in **3 of 8** handoff cases, up from 0. One prompt hints at a Skill. No matching call was observed in any of the six new ordinary handoffs or the unrelated controls. The original suite’s control about minutes in three and a half hours received “105” with the revised plugin, which is wrong. The paired score measures answer checks separately from positive tool use. The explicit-call suite requires both.

## Same six tasks, one prefix

After seeing missed invocations, I ran a follow-up using **all six** handoff requests in the new suite. The [generator](../direct.py) adds a single slash-command prefix and copies the two file fixtures verbatim. It removes only the unscored Skill-call check. Claude Code expands a slash command before the model responds, so a subsequent Skill call is not needed to establish invocation. Both columns exclude the same two unrelated controls.

| Request | [Ordinary](transfer-after.json) | [Direct](transfer-direct.json) | What happened |
| --- | --- | --- | --- |
| Cancelled release | Miss | Pass | The ordinary answer invented a reschedule. |
| Copied signature | Miss | Pass | The direct answer recovered PD-80 and the weight check. |
| Conflicting reports | Pass | Pass | Both withheld approval. Both ran long. |
| Planned shipment | Miss | Pass | Both expressed uncertainty. Only the direct answer returned exactly “unknown.” |
| One review left | Miss | Pass | Both identified Design. Only one returned the team name alone. |
| Regional pause | Miss | Miss | Both gave more than the single region requested. |
| **Total** | **1/6** | **5/6** | Two of the four additional passes came from stricter formatting. |

Each result is one run on fictional notes. The direct comparison was chosen after inspecting the other runs. It is exploratory. These checks can reward guessing, miss a contradiction or fail an accurate answer with extra words. The no-plugin score on the original ten cases changed from seven to six between runs. These small differences do not establish a general accuracy gain, a time saving or a result for Claude.

## What was right even when a check failed?

All three versions named **West** as the paused region. All three used extra words.
Conversely, the ordinary response for SE-402 had exactly the requested three lines but gave the wrong status.
If you paste an answer into a form, check the shape. If you act on a release decision, check the claim against the note.

The first two columns of counts below come from the saved runs.
The last two summarize an **unblinded, retrospective, AI-assisted reading** of those same answers.
No model was rerun. The original scores are unchanged.

| Six matched handoffs | Recorded pass | Logged handoff tool call | Main conclusion supported | Requested format met |
| --- | ---: | ---: | ---: | ---: |
| [No plugin](transfer-after.json) | 1/6 | 0/6 | 3/6 | 0/6 |
| [Ordinary request with plugin](transfer-after.json) | 1/6 | 0/6 | 4/6 | 1/6 |
| [Direct command with plugin](transfer-direct.json) | 5/6 | 2/6 | 6/6 | 4/6 |

- **Content.** Compare the main answer with the supplied facts. A wrong answer contradicts them. A missing answer omits the requested conclusion. A supported conclusion can include other questionable claims. The ordinary handbook answer correctly ends with “unknown” but mentions Git history without evidence.
- **Format.** Judge the requested structure independently. For the delivery order, a sentence containing only the ID and check qualifies. For the approval question, even allowing a separate opening “No,” every explanation ran past one sentence. The original checks passed all three.
- **Calls.** Count cases with at least one matching Skill tool event. The plugin was unavailable in the no-plugin arm. All six direct prompts supplied the [slash command](https://code.claude.com/docs/en/skills). Only the two file cases logged an additional matching call. The exports cannot establish which evidence the model read.

The [annotations and reasons](transfer-review.json) cover all 22 responses, including four control responses outside these totals.
On the [queue control](../../transfer-checks/control-queue/case.yaml), both responses failed the same check.
With the plugin, the model computed four but included its work. Without the plugin, it returned just “3.”

The [report generator](../handoff_cases.py) checks the two exports and the fixture text against a saved SHA-256 digest to prevent silent reuse after the evidence changes.
The digest checks which responses were reviewed. Readers can challenge the judgments by comparing each annotation with the answer.
For a new run, fix the content and format criteria before seeing outputs and hide the condition from reviewers.
[FollowBench](https://aclanthology.org/2024.acl-long.257/) distinguishes content and format constraints.
[IFEval §2.2](https://arxiv.org/html/2311.07911v1) discusses how relaxing checks can introduce false positives.
These papers motivate the distinction. This review uses its own case-specific criteria.

## Reproduce and challenge the results

`python -m eval.audit` checks the saved answers against the current regex patterns and verifies scores and tool-call counts. It makes no network requests. The two source notes in the offline ticket comparison are independent examples, not evidence of model performance.

For a fresh model run, follow the [environment instructions](../README.md). Use a clean checkout of the relevant commit for the plugin code. The generator is included on the current branch. The second run on the new set used a 128 MiB llama.cpp prompt cache to limit memory use. The prompts, graders, seed and model stayed the same. Review the two local fixture scripts before enabling scaffolding. A hosted backend can incur costs.

```bash
claude plugin eval . --eval-dir transfer-checks --scaffold --no-publish --trust-plugin \
  --model "$ANTHROPIC_MODEL" --ablation with-without --runs 1 --concurrency 1 --threshold 0.8
python -m eval.direct
claude plugin eval . --eval-dir generated-direct --scaffold --no-publish --trust-plugin \
  --model "$ANTHROPIC_MODEL" --ablation none --runs 1 --concurrency 1 --threshold 0.8
```

The generator refuses to replace an existing directory. Use a fresh checkout for another generated suite. The [earlier study](README.md) measured headings versus prose on identical facts. Its tie at 147/160 is a separate result.
