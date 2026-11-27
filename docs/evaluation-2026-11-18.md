# Evaluation of the November 18 fresh batch

Historical v6 results: a later [police-routing correction](police-harm-fix-2026-11-19.md) changed the prompt and police policy. These figures do not validate that later version.

Completed November 19, 2026. **Provisional synthetic evaluation, not clinical validation.**

Created 100 distinct scenarios in English and Egyptian Arabic (200 texts), added 12 review-only flags, and applied extraction/validation fixes shared by the CLI and UI. All inference used local Ollama with qwen3:4b-q4_K_M. Model weights were not trained, and no RAG was added.

## What was measured

Each report has a target new flag plus selected positive, denial and unknown checks. Unlisted flags are unannotated, not automatically unknown. Expected labels were authored by an AI assistant and need professional review. These scores do not measure complete extraction precision or service-level under-triage. An extraction failure counts as a failed check even when the expected value is unknown.

The 70 development and 30 held-out scenarios were assigned before inference, keeping translations together. Development cases were reused to compare fixes; repeated regression runs are not fresh batches. The held-out split has only two uncertainty-target scenarios (four texts), so uncertainty generalisation is particularly weakly tested.

## Results

| Run | Texts | Selected checks matched | New target flag matched | Texts matching every annotated check | Extraction failures | False assertions on annotated unknowns |
|---|---:|---:|---:|---:|---:|---:|
| expanded-v2-development | 140 | 337/434 (77.6%) | 104/140 | 68/140 | 3 | 29 |
| v3-development | 140 | 325/434 (74.9%) | 93/140 | 66/140 | 11 | 32 |
| v4-development | 140 | 371/434 (85.5%) | 105/140 | 92/140 | 3 | 15 |
| v5-development | 140 | 373/434 (85.9%) | 109/140 | 92/140 | 2 | 14 |
| v6-development | 140 | 375/434 (86.4%) | 112/140 | 93/140 | 2 | 12 |
| v5-holdout | 60 | 164/190 (86.3%) | 43/60 | 35/60 | 0 | 6 |
| v6-holdout-verification | 60 | 162/190 (85.3%) | 40/60 | 32/60 | 0 | 6 |

**Interpretation:** the final v6 verification matched 375/434 development checks and 162/190 held-out checks. Only 93/140 development texts and 32/60 held-out texts matched *all* their annotated checks. Successful structured output is not evidence that every fact or service decision is correct.

### Version selection and encoding repair

V5 was selected using development results before the first held-out inference run; see [recorded selection](../eval/reports/selection-before-holdout.json). That original held-out run matched 164/190 checks. Packaging inspection then found that PowerShell had replaced one new Arabic prompt example with question marks. V6 restores only that example to its intended Arabic. Both splits were rerun to verify this mechanical repair. The original result is preserved. **The v6 held-out verification is a reuse of the fixed set, not a new unseen batch.** No semantic prompt tuning was selected from held-out errors.

All 100 Arabic test reports were checked against the TSV and found intact; the encoding defect affected one prompt example, not the dataset. The active prompt now has a test rejecting question-mark corruption. Historical v5 files remain solely for reproducing the earlier run.

## Serious-fact misses

The following diagnostic counts check annotated individual facts that can directly trigger an existing CRITICAL rule. They are not service-level critical-miss rates: another fact may still trigger a service, and conjunctive rules are not fully covered by this diagnostic.

| Run | Annotated direct-trigger checks | Missed trigger facts |
|---|---:|---:|
| expanded-v2-development | 32 | 9 |
| v5-development | 32 | 5 |
| v6-development | 32 | 5 |
| v6-holdout-verification | 20 | 0 |

Final v6 missed trigger facts:

- v6-development: FRESH-20261118-026 ar-EG - `severe_bleeding`.
- v6-development: FRESH-20261118-059 ar-EG - `responds_to_voice`.
- v6-development: FRESH-20261118-067 ar-EG - `threat_to_kill`.
- v6-development: FRESH-20261118-092 en - `gunshot_or_stab`.
- v6-development: FRESH-20261118-092 ar-EG - `gunshot_or_stab`.

## Language and target-category results

| Split/language | Selected checks matched | Target matched |
|---|---:|---:|
| v6-development / en | 195/217 | 59/70 |
| v6-development / ar-EG | 180/217 | 53/70 |
| v6-holdout-verification / en | 84/95 | 21/30 |
| v6-holdout-verification / ar-EG | 78/95 | 19/30 |

| New target flag | Development target matches | Held-out verification target matches |
|---|---:|---:|
| `allergy_reported` | 12/12 | 3/4 |
| `animal_bite` | 11/12 | 3/4 |
| `heat_exposure` | 11/12 | 2/4 |
| `pregnancy_bleeding` | 12/12 | 4/4 |
| `diabetes_related_problem` | 10/12 | 3/4 |
| `water_flooding` | 11/12 | 3/4 |
| `chemical_spill` | 9/12 | 3/4 |
| `lift_entrapment` | 6/12 | 2/4 |
| `stalking_or_harassment` | 6/12 | 2/4 |
| `suspicious_package` | 10/12 | 4/4 |
| `arson_attempt` | 9/10 | 6/10 |
| `weapon_assault` | 5/10 | 5/10 |

## Reliability and latency

| Final run | Retries | Raw non-verbatim quotes / known observations, all attempts | Cleared final flags | Median / p95 latency | Language pairs with different service levels |
|---|---:|---:|---:|---:|---:|
| v6-development | 12 | 12/360 | 7 | 1.52s / 3.31s | 18/68 |
| v6-holdout-verification | 3 | 6/177 | 1 | 1.81s / 4.14s | 7/30 |

Latency includes retry and load time. These are measurements on this laptop, not deployment guarantees. Language agreement is not proof of correctness. The model still misses or misinterprets explicit facts, especially in Arabic and when several facts overlap.

Final extraction failures:

- FRESH-20261118-035 en: No supported facts remain after evidence cleanup; human review required
- FRESH-20261118-067 ar-EG: No supported facts remain after evidence cleanup; human review required

## Changes applied

- Added 12 binary flag definitions and configurable bilingual `review_alerts`; kept every original flag definition and all 25 scoring rules unchanged. Sending recommendations still start at HIGH for ambulance.
- Evidence is generated before its flag, with clearer uncertainty and overlapping-fact examples. Explicit unknown wire observations are discarded into the existing unknown defaults; they do not assert facts.
- Repeated observations agreeing on a value collapse to the first quote, which still requires exact verification. Conflicting values receive a specific retry message. Unsupported asserted facts still fail if cleanup removes them all.
- Responses are bounded to 1024 generated tokens at 4096 context. A length-limited response is an error even if a prefix happens to parse as JSON.
- Raw attempts, results, errors, timing, dataset/source hashes and model digest are logged locally for evaluation. The UI does not automatically persist ordinary user reports.

## Policy gaps and limitations

New categories alone add review alerts, not invented urgency levels. An arson attempt without confirmed flames may still have no matching fire rule. Existing supported flames, injury, weapon or violence facts continue to trigger the original rules. The broad retained weapon-present policy can also assign police CRITICAL for a carried weapon when an attack is denied. Qualified review of the rubric is still needed.

No independent gold service-level labels were created for this batch. Full M6 service metrics, a retrained baseline, real Egyptian calls, professional label review, production logging, fallback and multi-turn validation remain outstanding. The historical workbook is small and partly translated from foreign sources; the new batch is entirely synthetic. This prototype is not established as safe for live emergency use. Browser visual verification and a fresh-PC install were not performed.

## Novelty and preserved data

All 200 reports are distinct under case/punctuation/Unicode normalization. Registration checked the accessible workbook reports, prompt examples, fixtures, Python tests and extraction logs: 368 prior reference strings plus source-file scans, with no duplicate or >=0.70 token-Jaccard match. The registry now contains all 200 texts and must travel with the project. This cannot prove semantic novelty or absence from Qwen pretraining. Future batches need a new incident/wording review as well as `--register`.

Original workbook SHA-256 (unchanged): `3044b16f0ac1a0d88906f890d7f4c4219b4cc9d72076dfb7ef3ad11529f3f35e`.

## Files to review

- [100 bilingual cases, TSV](../eval/datasets/fresh-2026-11-18.tsv) and [frozen JSON annotations](../eval/datasets/fresh-2026-11-18.json).
- [100-row review CSV](../eval/reports/Fresh-100-review.csv): both reports, all extracted quotes/flags, expected selected checks, mismatches, levels, errors and empty reviewer columns. UTF-8 with BOM preserves Arabic in Excel.
- [Evaluation instructions](../eval/README.md), [novelty audit](../eval/datasets/fresh-2026-11-18.novelty.json), and [critical-trigger detail](../eval/reports/critical-trigger-checks.json).
- Each run in `eval/reports` has `.jsonl`, `.summary.json` and `.manifest.json` files. Code snapshots under `eval/snapshots` preserve earlier variants.

60 unit tests passed after the encoding repair, including original rule alternatives, review alerts, exact evidence, retry/error behavior, dataset uniqueness, metrics and prompt examples.


## Final regression checks and saved package

- Short workbook check with prompt v6: 6/6 schema-valid replies, no cleanup. This is format compliance, not accuracy. The workbook SHA-256 remains unchanged.
- The UI's shared analysis function was exercised with the owner's original misspelled accident/knife report. It returned ambulance CRITICAL, police CRITICAL and fire NONE, with prompt v6 and rules v1.1-review-alerts. **It still incorrectly asserted severe bleeding from unspecified bleeding.** This known semantic error is unresolved and this separate regression example is not included in the 200-text metrics. See `eval/reports/original-report-v6.json`.
- Local Ollama reported the complete model allocation in VRAM at 4096 context after inference. See `eval/reports/final-gpu-status.json`.
- Complete source, workbook, cases, registry, review CSV and results are saved in `najda-triage-evaluation-2026-11-19.zip` under the workspace `checkpoints` folder. Python, Ollama and model weights are installed separately. Restart any running NAJDA UI to load the update.
