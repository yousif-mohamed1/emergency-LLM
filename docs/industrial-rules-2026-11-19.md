# Industrial and factory extension

The owner selected these draft HIGH rules on November 19. Existing police intentional-harm rules remain unchanged. These are configurable prototype policies, not professionally validated dispatch guidance. Recommendations remain advisory; report inference stays local through Ollama.

| Rule | Required reported facts | Recommendation level |
| --- | --- | --- |
| AMB-14 | A person/body part currently caught or crushed by machinery/load | Ambulance HIGH |
| AMB-15 | Chemical exposure AND injured/unwell person (`patient_present=yes`) | Ambulance HIGH |
| FIRE-07 | Machinery entrapment OR chemical spill OR confined-space danger OR exposed electrical hazard | Fire/rescue HIGH |

Existing CRITICAL matches take precedence. Accidental harm does not itself imply police involvement; separately supported intentional harm still triggers POL-01. Existing fire-cordon and other police rules also remain. Chemical exposure without a reported patient raises review only. These hazards may occur outside factories; the policy depends on the hazard, not the word “factory”.

Four new evidence-backed flags bring the total to 68. Prompt v9 distinguishes routine work, empty equipment, exposure and injuries. Four bilingual review alerts supplement the new rules. Unknown and denied facts do not trigger them. Exact evidence validation remains unchanged. The existing non-emergency override is unchanged, including its intentional-harm exception.

## Verification

- 68 unit tests passed, covering every rule alternative, required facts, unknown/denial behavior, evidence cleanup, HIGH ambulance sending, CRITICAL precedence and preserved police routing.
- Eight targeted bilingual scenarios (16 texts): 15/16 target-presence checks passed; all eight positive texts detected their target. Negative checks allow either no or unknown, but never yes. This is a small development check, not independent accuracy evaluation or full gold annotation.
- Known failure: Arabic empty-tank inspection incorrectly asserted confined-space danger from a verbatim but semantically unsupported quote, producing a false fire/rescue HIGH. English empty-tank text also incorrectly produced `location_type=vehicle`; this is outside the target metric. Exact quotation does not establish semantic correctness.
- Workbook short check: 6/6 schema-valid, zero cleanup. Workbook SHA256 remains `3044b16f0ac1a0d88906f890d7f4c4219b4cc9d72076dfb7ef3ad11529f3f35e`.
- Raw local replies: `eval/reports/industrial-v9-extraction.jsonl`. Saved rule replay: `industrial-v9-scoring.jsonl`. Fixture: `tests/fixtures/industrial_cases.json`.

The prior 200-text evaluation and 20-text police extraction batch were not rerun. Older saved metrics belong to their recorded prompt versions. No fine-tuning, RAG, new dependency or workbook edits were introduced.

The restarted local UI API returned HTTP 200 for the Arabic machinery-entrapment fixture: ambulance HIGH, fire HIGH, police NONE, rules v1.3-industrial. Response saved as `eval/reports/industrial-live-ui-v9.json`. Browser appearance was not inspected.
