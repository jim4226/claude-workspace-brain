# Evaluating Workspace Brain

[Read the results and inspect every answer](evidence/README.md). The memory-format test and the native Claude Code plugin test measure separate questions. All fixtures are fictional.

## Inspect the published run

Run these from the root with Python 3.11 or a compatible version. These commands make no network calls.

```sh
python -m eval.audit
python -m eval.handoff_cases
python -m eval.demo
python -m eval.abtest --three-way --dry-run
python -m eval.rotate --dry-run
```

Open `eval/results/direct-review.html` to inspect the [six matched handoffs](evidence/handoff-retest.md#what-was-right-even-when-a-check-failed).
The report separates the original checks and logged tool calls from a retrospective review of content and formatting.
The earlier notes-versus-prose study is in `eval/results/handoff.html`.
Both pages are self-contained. The audit rebuilds the prompt plans and recomputes the exported grader statistics.

## Repeat the local model comparison

The reference run used [Qwen3-4B-Instruct-2507 Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9) and [llama.cpp b13729](https://github.com/ggml-org/llama.cpp/releases/tag/b13729) with Vulkan offload, flash attention, one slot and a 24,576-token context. The GGUF SHA-256 is `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. Backend, hardware and sampling differences can change responses.

Use a temporary environment, a fresh local-only key and a loopback server. In a POSIX shell, put a newly generated random value in `WORKSPACE_EVAL_LOCAL_KEY`. Never use a cloud credential. Run the server in a separate terminal with the same temporary variable. The reference run used an API key file outside the project. This example uses the server's environment variable instead.

```sh
LLAMA_API_KEY="$WORKSPACE_EVAL_LOCAL_KEY" llama-server \
  -m /path/to/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  --host 127.0.0.1 --port 8080 --no-webui -c 24576 -np 1 -ngl all -fa on \
  --alias qwen3-4b-instruct-2507 --jinja --seed 417 --temp 0 -t 5
```

Run each script with a fresh output name. The first uses the Messages endpoint. The second enforces A/B/C/D using llama.cpp's grammar option and a chat-completions endpoint. Leaving `--local-url` out of the SDK run selects the configured API and may incur charges.

```sh
python -m pip install anthropic==0.100.0
python -m eval.abtest --three-way --run --local-url http://127.0.0.1:8080 \
  --model qwen3-4b-instruct-2507 --output eval/results_local.json
python -m eval.rotate --run --port 8080 --output eval/results_local_rotated.json
python -m eval.abtest --three-way --verify eval/results_local.json
python -m eval.rotate --verify eval/results_local_rotated.json
```

## Repeat the native plugin tests

Use Claude Code 2.1.358 with an isolated configuration directory and local Messages-compatible backend. Run this in a disposable environment with no cloud credentials or personal project files. Verify the server is listening locally first. Other configurations may send requests to a provider and incur charges. Review the plugin, hooks and four fixture shell scripts before trusting this checkout. The scripts create synthetic files in temporary working directories. Only the paired suite needs `--scaffold`.

```sh
export ANTHROPIC_BASE_URL=http://127.0.0.1:8080
export ANTHROPIC_AUTH_TOKEN="${WORKSPACE_EVAL_LOCAL_KEY:?use a new local key}"
export ANTHROPIC_MODEL=qwen3-4b-instruct-2507
export ANTHROPIC_DEFAULT_HAIKU_MODEL="$ANTHROPIC_MODEL"
export ANTHROPIC_DEFAULT_SONNET_MODEL="$ANTHROPIC_MODEL"
export ANTHROPIC_DEFAULT_OPUS_MODEL="$ANTHROPIC_MODEL"
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
export CLAUDE_CONFIG_DIR="$(mktemp -d)"
export NO_PROXY=127.0.0.1,localhost
claude plugin validate .
claude plugin eval . --no-publish --trust-plugin --model "$ANTHROPIC_MODEL" \
  --ablation with-without --runs 1 --concurrency 1 --threshold 0.8 --scaffold
claude plugin eval . --no-publish --trust-plugin --model "$ANTHROPIC_MODEL" \
  --ablation none --runs 1 --concurrency 1 --threshold 1 --eval-dir skill-smoke
claude plugin eval . --no-publish --trust-plugin --model "$ANTHROPIC_MODEL" \
  --ablation none --runs 1 --concurrency 1 --threshold 1 --eval-dir slash-checks
```

Run each separately. A nonzero exit is expected when any case misses the threshold. Inspect the run status and the answer before drawing conclusions. Keep raw traces, settings, private paths and tokens out of source control. Stop the server and discard the temporary key when finished.

## Earlier two-condition evaluation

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
