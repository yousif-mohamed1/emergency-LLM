# Fresh bilingual evaluation batch

`datasets/fresh-2026-11-18.json` is the frozen evaluation input. The TSV beside it is an easy-to-read authoring copy. It contains **100 scenarios / 200 texts**, covering 12 new flags. Both language versions stay in the same split: **70 development scenarios / 140 texts**, and **30 held-out scenarios / 60 texts**. The split was assigned before inference. The author saw all scenarios while creating them; the held-out model results are not used to choose fixes.

The 20 attempted-arson/weapon-assault scenarios include threats versus attempts, attempts without visible fire, weapons without attacks, attacks without confirmed wounds, past events, and misspellings. The other categories have eight scenarios each, with positive reports, denials and uncertainty. Some incident concepts (such as suspicious packages and weapon attacks) existed in the workbook already; the *reports and explicit flag distinctions* are new. This is not a claim that every incident category is unprecedented.

## Labels and limits

Annotations are **synthetic and provisional**, authored by an AI assistant and not reviewed by emergency-service professionals. Each report has a target flag plus selected checks on other flags. **Unlisted flags are unannotated, not assumed unknown.** Scores measure these selected checks, not full extraction precision, clinical accuracy, or dispatch suitability. There are no independent gold service-level labels in this batch. Bilingual service disagreement measures consistency only, not correctness.

No fine-tuning or retrieval index has been built. No test text has been inserted into the extraction prompt. Local Ollama sees each test only as an inference input; its weights are unchanged. Repeating a frozen test measures a regression, not performance on a new unseen batch.

## Running locally

From the project root, with local Ollama running:

```powershell
py -3 -X utf8 -m najda.evaluate eval/datasets/fresh-2026-11-18.json --check-only
py -3 -X utf8 -m najda.evaluate eval/datasets/fresh-2026-11-18.json --split development --output eval/reports/my-development-run.jsonl
py -3 -X utf8 -m najda.evaluate eval/datasets/fresh-2026-11-18.json --split holdout --output eval/reports/my-final-test.jsonl
```

Use a new output name each time. Existing runs are never overwritten. The runner saves the input, expected selected checks, raw replies from **every attempt**, cleaned flags, advisory service levels, errors and latency locally in JSONL. A manifest records dataset/code hashes and the local model digest. A separate summary counts selected flag matches, denials, false assertions on annotated unknowns, extraction errors, non-verbatim quotes across attempts, cleanup, latency and language-pair service disagreement. Inference failures count as failed checks, including checks whose expected value is unknown. Initial model loading is included in latency.

## Preventing reuse in future batches

Create a **new** JSON batch with new IDs and both language reports; keep translations and incident variants in the same split. Do not use case IDs, reordered sentences, changed names or new translations of old scenarios as evidence of novelty. Compare the actual incidents as well as the wording.

```powershell
py -3 -X utf8 -m najda.evaluate eval/datasets/your-new-batch.json --register
```

Registration checks normalized text against workbook reports, prompt examples, fixtures, Python tests, historical extraction logs and `eval/seen-reports.jsonl`. It rejects duplicates and screens for high token overlap (Jaccard >= 0.70); flagged texts must be rewritten before registration. Successful registration appends both texts to the local registry. **Keep this registry when moving the project.** The current batch is already registered; registering it again correctly fails.

This lexical check cannot guarantee semantic novelty or prove a text was absent from Qwen's pretraining. It covers the accessible project corpus, not unseen external training data. Future batches still need a human check for paraphrased duplicates. Existing frozen tests remain available for repeatable regression runs.

## New flags and policy

The 12 new binary flags have configurable `review_alerts` in `config/rules.yaml`. A supported `yes` adds a review reason and a bilingual follow-up question, within the existing two-question limit. Missing location/detail still take priority. `no`/unknown do not trigger that alert. No standalone urgency levels were invented for new categories. Existing supported symptom, fire, violence and weapon flags continue to trigger the original 25 scoring rules. A new incident can therefore show NONE plus a review alert; NONE does not establish safety or that no service is needed.

This targeted batch is part of evaluation work, **not completion of M6**: reviewed workbook service metrics, independent flag review, baseline comparison and real-call validation remain outstanding.

## Encoding repair on November 19

Prompt v5 was selected before the first held-out inference run. Packaging inspection then found that one new Arabic example had been replaced with question marks by an ASCII shell pipe. Prompt v6 changes only that example back to its intended Arabic text. Development and held-out results are rerun on the same frozen texts for verification. The v5 held-out result is retained separately. The v6 rerun is not a new unseen batch, and no semantic prompt changes were selected from held-out errors.
