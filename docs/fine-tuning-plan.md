# Fine-tuning plan: teach the extractor to read definitions, not memorize data

## Goal

Fine-tune the local fact extractor (Qwen3-4B) so it **follows whatever flag definitions it is given**. It should handle new wording, new situations and new flags without memorizing training examples.

Only the extractor changes. The YAML rules still decide urgency, so every recommendation stays explainable. Fine-tuning changes the scope set in `build-plan.md` section 1 ("Fine-tuning a language model" was out of scope). Record that change there when this work starts.

## Where we start

| Item | Today |
| --- | --- |
| Model | `qwen3:4b-q4_K_M` via Ollama, prompt v10, no trained weights |
| Data | 110 workbook scenarios + 100 fresh scenarios, each in English and Arabic (~420 texts); labels partial and provisional |
| Held-out baseline | 162/190 checks; 32/60 texts fully correct |
| Tools we reuse | `verify_evidence()`, `Flags` schema, `evaluate.py`, `audit_novelty()`, `eval/seen-reports.jsonl` |

**Main risk:** ~420 texts is too small. Training on them directly would teach the model these texts rather than the skill.

## How we know it worked (success criteria)

Fine-tuned vs. base model, on data that never touched training:

1. **Held-out texts:** more checks right and more texts fully correct. No new misses on critical facts.
2. **Held-out flags:** flags never seen in training are extracted from their definitions alone, at least as well as the base model.
3. **Changed definitions:** when a definition is altered, the answer follows the new definition.
4. **Quotes:** no increase in evidence that fails the exact-quote check, and no increase in failed extractions.

If (1) improves but (2) and (3) do not, the model memorized. Do not ship it.

---

## Step 1: Freeze the test sets (before any training data exists)

- Keep the frozen 60 held-out texts and everything in `eval/seen-reports.jsonl` out of training forever.
- Pick ~10 **held-out flags** that never appear in training, across services and including one categorical flag. Examples: `animal_bite`, `lift_entrapment`, `heat_exposure`, `suspicious_package`, `hit_and_run`.
- Write ~40 bilingual **changed-definition tests**, e.g. "fall: count only falls from above 2 metres," where the expected answer follows the new wording.
- Save these lists in `eval/finetune-holdout.json` and commit them before generating any data.

**Done when:** the held-out lists are saved, and a check refuses any training example that touches them.

## Step 2: Build the data generator

A script (`src/najda/finetune_data.py`) that produces training examples in the same chat format `extract_flags()` sends to Ollama:

1. **Situations:** start from a list of situation templates (not texts). Have a stronger model write many reports per template, varied by:
   - dialect, Arabizi and mixed Arabic/English,
   - typos, long rambling calls, irrelevant chatter,
   - denials, hypotheticals, past events, second-hand reports.
2. **Random flag subsets:** each example's system prompt lists 10–30 flags, shuffled, with irrelevant ones mixed in. The answer contains only listed flags.
3. **Changed definitions:** in ~10% of examples, alter a definition and relabel to match.
4. **Empty and uncertain cases:** include reports where the right answer is few or no facts, and cases that must stay `unknown`.
5. **Filter every example** through the `Flags` schema and `verify_evidence()`. Drop anything whose quote is not exact.
6. **Novelty check:** run `audit_novelty()` against `seen-reports.jsonl` and the Step 1 lists.

**Done when:** 2,000–5,000 examples pass all filters, a person has reviewed a random 100 with an error rate written down, and the dataset is split by **template** into train/validation (about 90/10).

## Step 3: Measure the base model on the new tests

Run the untrained model through `evaluate.py` on the held-out texts, held-out flags and changed-definition tests. This is the number to beat. Save it in `eval/reports/`.

**Done when:** the baseline report is saved with the prompt version and model name.

## Step 4: Train (QLoRA)

- **Tool:** Unsloth or Hugging Face PEFT, on the full-precision `Qwen/Qwen3-4B` weights (not the Ollama GGUF).
- **Settings to start:** LoRA rank 16, alpha 32, learning rate ~1e-4, 1–3 epochs, loss on the JSON answer only, thinking disabled (matching `think: false`).
- **Memory:** QLoRA on a 4B model needs roughly 8–12 GB of GPU memory. Check the GPU first, and use cloud (e.g. Colab) if it is too small.
- **Stop early:** evaluate the validation split each epoch and keep the best checkpoint. A falling train loss with a flat or rising validation score means memorizing.
- Keep a small mix (~10%) of general Arabic/English instruction data so the model keeps its general language skills.

**Done when:** a checkpoint beats the baseline on the validation split, with logs and settings saved.

## Step 5: Export to Ollama

1. Merge the LoRA adapter into the model.
2. Convert to GGUF and quantize to `q4_K_M` (llama.cpp).
3. Write an Ollama `Modelfile` with the same chat template, and create e.g. `najda-qwen3-4b-ft`.
4. Add the new name to the allowed models in `extract.py` (next to `DEFAULT_MODEL` and `GEMMA_MODEL`). Keep the base model as the default for now.

**Done when:** `python -m najda.extract --text "..." --model najda-qwen3-4b-ft` returns valid flags, and the unit tests pass.

## Step 6: Final comparison

Run the same `evaluate.py` commands for base and fine-tuned models on:

- the frozen 60 held-out texts,
- the held-out flags,
- the changed-definition tests,
- the critical-trigger checks in `eval/reports/critical-trigger-checks.json`.

Write `docs/evaluation-finetune-<date>.md` with both models side by side, failures listed, and the success criteria above marked pass/fail.

**Done when:** the report exists. Switch `DEFAULT_MODEL` only if all four criteria pass.

## Step 7: Repeat or stop

- **Memorizing** (held-out texts up, held-out flags flat): more variety, fewer epochs, lower rank. Do not add more copies of the same situations.
- **Underfitting** (everything flat): more data or one more epoch.
- Every round uses **fresh** test data. Once results have been used to make a choice, that set is a regression test, not an unseen test.

---

## Limits to state in the final report

- All training data is synthetic. Real Egyptian calls and dispatcher decisions remain the best data and are still missing.
- A 4B model has a ceiling. Better generalization is not the same as handling anything.
- Labels are provisional and not clinically reviewed. This stays an advisory research prototype.

## Order of work

| Step | Output |
| --- | --- |
| 1 | `eval/finetune-holdout.json` |
| 2 | `src/najda/finetune_data.py` + checked dataset |
| 3 | Baseline report on new tests |
| 4 | Best LoRA checkpoint + training log |
| 5 | Ollama model `najda-qwen3-4b-ft` |
| 6 | `docs/evaluation-finetune-<date>.md` |
| 7 | Decision: ship, repeat or stop |
