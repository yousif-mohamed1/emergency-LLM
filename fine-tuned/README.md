# fine-tuned/: teaching the extractor to follow definitions

This folder implements [docs/fine-tuning-plan.md](../docs/fine-tuning-plan.md). It **reads** the original project (`src/najda`, `config`, `eval`) and never changes it. The app keeps using the base model until the comparison in Step 6 passes.

## What is here

| File | Purpose |
| --- | --- |
| `holdout.json` | 10 flags that never appear in a training prompt (Step 1) |
| `changed_definitions.json` | 8 bilingual tests where a flag's definition is changed; the answer follows the new definition |
| `source/*.jsonl` | Hand-labelled source scenarios (every stated fact labelled, exact quotes) |
| `finetune.py build` | Validates sources, checks novelty against `eval/seen-reports.jsonl`, writes `data/` |
| `finetune.py eval` | Runs any Ollama model on the test sets and scores it |
| `train.py` | QLoRA training (`train`), token-length check (`check`), adapter merge (`merge`) |
| `test_finetune.py` | Guards: holdout flags never reach training, quotes are exact, prompt matches production |

## How the data teaches skill instead of memory

Each source text becomes several training prompts:

- **Random flag subsets.** 8–20 flags, shuffled, mixed with irrelevant ones. The answer contains only the listed flags, so the model must read the list.
- **Renamed flags.** About 10% of prompts rename flags to `fact_01`, `fact_02`, …, so only the definition says what to extract.
- **Production prompts.** About 10% list every trainable flag in production order, so the real prompt is still covered.
- **Template split.** Validation uses whole situations (templates) that are never trained on.

## Status (2026-11-20)

- Pipeline built and tested: `python -m unittest discover -s fine-tuned -p "test_*.py"` (7 tests pass).
- **Seed data only:** 14 scenarios (28 texts). 72 training examples is far too few to train on. It proves the pipeline end to end; it is not a training set.
- Base model baseline, `reports/base-seed-2026-11-20.summary.json` (one attempt, no retry, synthetic and provisional):

| Test set | Checks correct | Target facts correct | False facts | Missed facts |
| --- | --- | --- | --- | --- |
| Validation (2 texts) | 28/32 | 10/14 | 0 | 4 |
| Held-out flags (8 texts) | 87/120 | 9/10 | 10 | 23 |
| Changed definitions (16 texts) | 6/16 | 6/16 | 8 | 2 |

  The base model mostly ignores changed definitions (6/16). It also fills in "no" for unstated facts, which its own prompt forbids. These are the behaviours fine-tuning should fix.

## Steps

### 1. Add source data (the main remaining work)

Target **300–600 bilingual scenarios** (600–1,200 texts → 2,000–5,000 training prompts). Add them as new files in `source/`, one JSON object per line:

```json
{"id": "FT-0001", "template": "kitchen-scald",
 "reports": {"en": "...", "ar-EG": "..."},
 "labels": {"en": {"burn_or_scald": ["yes", "exact quote"]}, "ar-EG": {"burn_or_scald": ["yes", "اقتباس حرفي"]}}}
```

Rules, checked by `build`:

- Label **every** fact the text states, using the definitions in `src/najda/schema.py` and the habits shown in prompt v10. Unstated facts are left out. Explicit uncertainty uses `"unknown"` with the uncertainty quote.
- Each quote must appear in the text exactly. English and Arabic must have the same flags and values.
- Vary the wording: dialect, Arabizi, typos, long rambling calls, denials, hypotheticals, past events, second-hand reports.
- Use a new `template` for each distinct situation. Several texts may share a template.
- A text with a held-out flag automatically becomes test data, so include some of those too.

After `build`, have a person review a random 100 texts and record the error rate.

### 2. Build and measure the base model

```powershell
python -X utf8 fine-tuned\finetune.py build
python -X utf8 fine-tuned\finetune.py eval --model qwen3:4b-q4_K_M --output fine-tuned\reports\base-<date>.jsonl --cases fine-tuned\data\eval_validation.jsonl fine-tuned\data\eval_heldout_flags.jsonl fine-tuned\data\eval_changed_definitions.jsonl
```

### 3. Set up training (once)

Use a separate environment so the app's Python stays untouched:

```powershell
python -m venv fine-tuned\.venv
fine-tuned\.venv\Scripts\pip install torch --index-url https://download.pytorch.org/whl/cu128
fine-tuned\.venv\Scripts\pip install -r fine-tuned\requirements.txt
fine-tuned\.venv\Scripts\python fine-tuned\train.py check
```

`check` prints how many examples fit `--max-length` tokens. The full-flag prompt is the longest.

### 4. Train

**Measured on the 6 GB laptop (2026-11-21):** about 100 s per example even at rank 8 and 2,560 tokens, because memory overflows into shared system RAM (`out/job1-trial-results.json`). That is roughly 50 hours per epoch, so training runs in the cloud instead. Upload `cloud/najda-ft-upload.zip` to Google Drive `MyDrive/najda-ft/` and run `cloud/najda_finetune_colab.ipynb`. It trains, merges, converts and quantizes, then leaves `najda-ft-q4_K_M.gguf` in Drive. Rebuild the zip if `train.py` or the data changes. The local command below is for a GPU with at least 12 GB:

```powershell
fine-tuned\.venv\Scripts\python fine-tuned\train.py train
```

The defaults target the 6 GB RTX 3060 Laptop GPU: 4-bit base, rank 16, batch 1 × 8 accumulation, 2 epochs with early stopping. If it runs out of memory, try `--max-length 3072`; that drops the longest (full-flag) prompts. Otherwise run the same script on a bigger GPU (for example Colab), where you can raise `--max-length` and `--rank`.

Watch `out/train_log.json`. A falling train loss with a rising eval loss means the model is memorizing.

### 5. Export to Ollama

```powershell
fine-tuned\.venv\Scripts\python fine-tuned\train.py merge
# llama.cpp (https://github.com/ggml-org/llama.cpp):
python llama.cpp\convert_hf_to_gguf.py fine-tuned\out\merged --outfile fine-tuned\out\najda-ft-f16.gguf
llama.cpp\build\bin\llama-quantize fine-tuned\out\najda-ft-f16.gguf fine-tuned\out\najda-ft-q4_K_M.gguf q4_K_M
ollama show qwen3:4b-q4_K_M --modelfile > fine-tuned\out\Modelfile
# Edit the FROM line in fine-tuned\out\Modelfile to: FROM ./najda-ft-q4_K_M.gguf
ollama create najda-qwen3-4b-ft -f fine-tuned\out\Modelfile
```

### 6. Compare

Run the Step 2 `eval` command again with `--model najda-qwen3-4b-ft` and a new `--output`. Then compare against the success criteria in the plan:

- better on validation,
- at least as good on held-out flags,
- better on changed definitions,
- no increase in non-verbatim quotes.

Only then consider switching the app's model (a change to `src/najda`, decided separately).

## Limits

- All data is synthetic and the labels are provisional. Real Egyptian calls remain the best data.
- `eval` makes one attempt per case and skips the app's retry and cleanup. Scores measure the raw model, not the full app.
- The test sets here are small. Treat differences of one or two cases as noise.
