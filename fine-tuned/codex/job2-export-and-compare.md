# Job 2: merge, export to Ollama, compare, report

Run this only after cloud training has finished and the user has put these two files in `fine-tuned/out/`: `najda-ft-q4_K_M.gguf` and `train_log.json` (downloaded from Google Drive `MyDrive/najda-ft/`). Training, merging and GGUF conversion already happened in the cloud notebook `fine-tuned/cloud/najda_finetune_colab.ipynb`, so skip any merge or llama.cpp step.

You are working in the NAJDA project (Windows, PowerShell). Working directory: the project root `najda-triage`.

## Hard rules
- Only create or change files inside `fine-tuned/`. Do NOT edit `src/`, `config/`, `eval/`, `tests/`, `docs/` or the project root. Do NOT change the app's default model.
- Use `fine-tuned\.venv` for Python training tools; the main project's `python` for `finetune.py`.
- Never overwrite an existing report in `fine-tuned/reports/`.
- Report numbers exactly as measured. If a step fails, say so with the error text.

## Steps
1. Check training ended cleanly: read `fine-tuned/out/train_log.json`. Record the final train loss, every eval_loss and which step was best. If eval loss rose while train loss fell, say "possible memorizing" in the report.
2. Create the Ollama model `najda-qwen3-4b-ft` from the GGUF, reusing the base model's chat template so prompts are rendered exactly like the app's model:
   - `ollama show qwen3:4b-q4_K_M --modelfile > fine-tuned\out\Modelfile` (save as UTF-8 without BOM), then replace its `FROM` line with `FROM ./najda-ft-q4_K_M.gguf`. Keep every TEMPLATE, PARAMETER and other line unchanged.
   - `ollama create najda-qwen3-4b-ft -f fine-tuned\out\Modelfile`
   - Smoke test: run `python -X utf8 fine-tuned\finetune.py eval --model najda-qwen3-4b-ft --cases fine-tuned\data\eval_changed_definitions.jsonl --output fine-tuned\reports\ft-smoke-<date>.jsonl`. If most replies are errors (not valid JSON) or contain `<think>` text, STOP and report: that is an export/template problem, not a training result.
3. Compare on the same cases as the saved baseline `fine-tuned/reports/base-full-2026-11-20.summary.json`:
   `python -X utf8 fine-tuned\finetune.py eval --model najda-qwen3-4b-ft --output fine-tuned\reports\ft-full-<date>.jsonl --cases fine-tuned\data\eval_validation.jsonl fine-tuned\data\eval_heldout_flags.jsonl fine-tuned\data\eval_changed_definitions.jsonl`
4. Write `fine-tuned/reports/comparison-<date>.md`:
   - A table per test set (validation, heldout_flags, changed_definitions): base vs fine-tuned for checks correct, targets correct, texts all correct, false positives, misses, non-verbatim quotes, errors.
   - Pass/fail for each success criterion in `docs/fine-tuning-plan.md` ("How we know it worked"). Memorizing = validation improves but held-out flags and changed definitions do not.
   - Training settings used, training time, final losses.
   - 5 example cases where the fine-tuned model improved and 5 where it got worse (id, expected, base answer, fine-tuned answer).
   - Limits: synthetic, Claude-written labels not yet human-reviewed; one attempt per case without the app's retry; small changed-definition set (16 texts).

## Final message (keep it short)
Smoke-test result, the comparison table, the pass/fail verdict per criterion, and the report path.
