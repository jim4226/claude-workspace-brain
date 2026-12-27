# Does a structured handoff beat a plain summary?

**Looking for the plugin retest?** [See the same six handoffs with and without a direct Skill command](handoff-retest.md). The formatting experiment below is separate.

**They tied at 147/160 each.** A local Qwen3-4B model answered 118/160 correctly with only the latest update. These are 40 synthetic questions in four answer orders, across eight fictional projects. The [Claude Code plugin tests](#claude-code-plugin-tests) are a separate experiment.

The original five-question benchmark gave only one side the information needed to answer. This time both full contexts contain the **same sentences in the same order**. One adds section headings and line breaks. The plain summary joins the sentences into a paragraph. Every condition gets the latest update, the same question and the same four choices, including “Unknown.”

## One example that changed the interpretation

The notes say Inez can review print jobs. Today's update says she printed labels. Who signed off on the release? The record never says. In two answer orders, Qwen chose Inez or the receiving team with the plain summary. With headings, it chose “Unknown” both times.

The reverse happened on two rules. The structured condition missed that 51 maps require three batches of at most 25, and that a second queue opens only when the count exceeds 12 people. The summary got both right. Across the 160 paired trials, the conditions agreed on 145 correct and 11 incorrect answers. Each won twice.

![Offline demo comparing the model's answers on the warehouse example](../../docs/handoff-example.png)

From the repository root, run `python -m eval.demo` and open `eval/results/handoff.html`. Switch between notes, prose and no history, then inspect the four disagreements or all 160 trials. The page contains the recorded answers and makes no network calls.

## What the totals hide

| Question type | Structured | Plain summary | Latest update only |
| --- | ---: | ---: | ---: |
| Recover a prior fact or decision | 32/32 | 32/32 | 10/32 |
| Read a current detail | 32/32 | 32/32 | 32/32 |
| Resolve an updated status | 32/32 | 32/32 | 29/32 |
| Apply a prior rule | 22/32 | 24/32 | 17/32 |
| Recognize missing information | 29/32 | 27/32 | 30/32 |
| **All selected answers** | **147/160** | **147/160** | **118/160** |
| **Questions right in all four orders** | **35/40** | **35/40** | **23/40** |

The latest-update condition lacks evidence for 16 questions about prior facts and rules. The common answer key still scores a correct guess as correct and can penalize a reasonable abstention on those items. On the other 24 questions, a post-run breakdown gives **93/96, 91/96 and 91/96**. The better comparison for the effect of headings is structured against plain. These trials give no evidence of an overall accuracy advantage for headings. They cannot establish equivalence or a productivity gain.

## How the result was obtained

1. **First pass.** The [three-way harness](../compare.py) used the Anthropic Python SDK 0.100.0 against a local Messages-compatible endpoint. One order per question gave **32/40, 26/40 and 23/40**. The grader accepts a letter or its exact option echo. Extra prose or other format errors caused **6, 12 and 5** invalid answers. This made a comparison of factual accuracy hard to interpret. [Raw first pass](comparison.json)
2. **Sensitivity check.** [A second runner](../rotate.py) used the same questions, cycled the correct answer through all four positions, and constrained the output to one letter using llama.cpp's chat-completions endpoint. The resulting 480 answers are the basis for the table. Both the response constraint and the endpoint changed, so the score difference from the first pass cannot be attributed to a single change. [Raw rotated responses](rotation.json)
3. **Checks.** The seed is 417. Every paired input has the same update and options. Each call starts a new conversation. The scripts verify the prompt plan, reject incomplete or reordered data, and rescore recorded answers locally. The rotations of each question are correlated. Treat this as an exploratory test on a small, author-created fixture.

[Eight projects and answer keys](../handoffs.json) · [First-pass protocol](https://github.com/jim4226/claude-workspace-brain/commit/4cf0ca5dd54936e7a666fae0b20a536068f53f84) · [Rotation protocol](https://github.com/jim4226/claude-workspace-brain/commit/a58e9fa1ccdf8b4dd4e39a02e06234a4e685c0b0)

## Claude Code plugin tests

The model here was also local Qwen3-4B-Instruct-2507. Claude Code 2.1.358 ran the real `claude plugin eval` harness. No Claude model answered these questions. These small tests use one run per case and revision.

| Revision | With plugin | Without plugin | Handoff tool calls during eight handoffs | Explicit tool tests |
| --- | ---: | ---: | ---: | ---: |
| [First](plugin-first.json) · [explicit](skill-first.json) | 8/10 | 7/10 | 0/8 | 3/3 |
| [Interim](plugin-interim.json) · [explicit](skill-interim.json) | 9/10 | 6/10 | 1/8 | 1/3 |
| [Original baseline](plugin-paired.json) · [explicit](skill-explicit.json) | **8/10** | **7/10** | **0/8** | **2/3** |

- The [paired suite](../../evals) includes four file-based tasks, four inline handoffs and two unrelated controls. Both arms can access the same evidence. The plugin can inject the project file at session start. Seven handoffs make no Skill request, one hints that the Skill is available. The CLI reports Skill calls separately from the paired answer score. The final run's mean graded score was 91.7% with the plugin and 81.7% without it. A case passes at 80% of its scored checks. No automatic Skill calls were observed in the final paired run. The plugin can affect context even when the model skips the Skill.
- On the final run, Qwen gave a wrong number on the arithmetic control and contradicted itself by listing warehouse tickets and saying no IDs were available. The [explicit suite](../../skill-smoke) requires both the requested tool call and the answer checks. On one case the answer was correct but the model skipped the requested tool call.
- A separate [slash-command suite](../../slash-checks) supplied `/workspace-brain:handoff` directly. **4/6 passed** all checks. One answer added labels to correct counts. Another quoted an irrelevant embedded instruction while correctly identifying the ticket and dependency. [Inspect all six answers](slash.json)
- The CLI returned a nonzero status on all three final suites because some cases failed. The JSON files include every case. The checks cover specific content and formatting. A passing regex can still miss unsupported details. The results show that relying on automatic invocation is unreliable on this backend.
- The first revision missed “timing out” and allowed a contradictory ticket answer. The interim revision corrected both checks and added a startup hint. The final revision tightened the warehouse and decision checks and clarified the Skill's instructions. The individual rows document development iterations with changing graders, not independent replications.

The sanitized CLI extracts retain the source commit, model, prompt, final answer, tool names and grader decisions. They omit machine paths, session identifiers, raw traces and cost estimates. The offline audit verifies aggregate arithmetic against the recorded checks. A live rerun is needed to reproduce the CLI's tool observations.

## Verify without credentials

Run these commands from the repository root with Python’s standard library.

```sh
python -m unittest discover -s tests -v
python -m eval.abtest --three-way --verify eval/evidence/comparison.json
python -m eval.rotate --verify eval/evidence/rotation.json
python -m eval.audit
python -m eval.demo
```

The [rerun guide](../README.md) lists model, server, SDK and CLI settings. These tests use fictional projects only.
