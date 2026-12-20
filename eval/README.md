# Evaluating Workspace Brain

The [A/B harness](abtest.py) asks how much access to the notes changes a model’s answers about a fictional project. The [static linter](#static-linter) and [AI review](#ai-graded-review) check the quality of the document itself.

## Reproduce the comparison

From the repository root on `main`, use Python 3.8+ to preview the first prompt offline.

```bash
python3 -m eval.abtest --brain eval/fixtures/sample_brain.md --runs 3 --dry-run
```

The [synthetic notes](fixtures/sample_brain.md) describe a fictional payments dashboard. All [five questions](questions.json) ask about details in those notes, such as a blocked invoice export. Three repetitions give 15 pairs. The preview shows the input file, models, number of pairs and part of the first prompt. It makes no API calls and returns no scores.

Follow the [paid rerun instructions and reported results](../README.md#eval-harness-does-the-brain-help) for a scored run. Each pair uses two answer requests and one judge request. The judge sees the reference notes and both answers in randomized order. It scores accuracy, specificity and usefulness on a 0–10 scale each.

- Verify the input path in the preview. If the `--brain` path is missing, the script can use a local `WORKSPACE_BRAIN.md` or the fixture instead.
- Check `summary.n_pairs` in the output JSON. The script skips failed pairs and summarizes successful ones.
- Record the commit, prompts, model IDs, SDK version and any failures with the output. The interval uses the standard error across pairs, so repeated questions about the same project limit its interpretation.
- To evaluate another project, pass `--brain` and `--questions` with files you can share with Anthropic. Use the [question format](questions.json) and set `ABTEST_ANSWER_MODEL` and `ABTEST_JUDGE_MODEL` to change the defaults. Review saved answers before sharing them.

## Static linter

Run the [linter](../template/.claude/scripts/brain_lint.py) from a project with the hooks installed.

```bash
python3 .claude/scripts/brain_lint.py
```

The linter uses the Python standard library to score [six criteria](../README.md#linter) out of 100 points in total. It flags issues such as stale dates, oversized files or decisions without a rationale.

## AI-graded review

In Claude Code, [`/brain-grade`](../template/.claude/commands/brain-grade.md) runs the linter and reviews the notes for freshness, signal-to-noise, specificity, reason coverage and section balance. It asks for approval before applying edits. This review scores the document separately from the paired answer comparison.
