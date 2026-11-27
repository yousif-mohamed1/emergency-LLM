# Accidental digit injury routing

The caller's CNC-laser report was reproduced locally. Prompt v9 falsely asserted current entrapment, severe bleeding, a gunshot/stab wound, ongoing violence and a weapon from the same injury quote. Exact substring validation accepted the quote because it checks provenance, not meaning. The resulting rules correctly followed those incorrect inputs.

Prompt v10 explicitly separates accidental cutting, digit amputation, bleeding severity, ongoing entrapment and intentional attacks. The new `digit_amputation` flag covers partial/complete loss of a finger, fingertip or toe; a cut on a finger alone does not qualify. No keyword suppression is used: separately stated fire, heavy bleeding, entrapment and deliberate attacks retain their existing rules. This shared extractor is used by both CLI and UI.

`AMB-16` is a provisional HIGH ambulance-only rule for reported digit amputation. The review question confirms extent, bleeding and ongoing entrapment. Other independently supported rules can raise ambulance urgency or add rescue/police. An injury with no matching rule remains explicitly subject to human review; NONE is not an all-clear.

[MedlinePlus](https://www.medlineplus.gov/ency/article/000006.htm) advises immediate emergency medical help for a severed finger or other body part. This supports retaining urgent medical attention. It does **not** validate this project's HIGH label, service dispatch rules or Egyptian operational policy; these remain draft.

The context setting is now 8192 with the existing 1024-token output cap. The observed v9 input was 3819 tokens (3909 on retry); v10's exact-case input was 4090, requiring more than the former 4096 context once output is included. Increasing context alone did not fix the v9 misinterpretation. Prompt/schema changes produced the corrected observations.

Regression fixtures: `tests/fixtures/digit_injury_cases.json`. Run live extraction with:

```powershell
py -3 -X utf8 -m najda.evaluate tests/fixtures/digit_injury_cases.json --output eval/reports/digit-injury-check.jsonl
```

The evaluator checks annotated flags. Compare its saved `levels` with fixture `expected_levels` separately. Initial development results are in `eval/reports/digit-injury-v10.jsonl`; final results after tightening cut-versus-amputation wording are in `eval/reports/digit-injury-v10-final.jsonl`. This is a targeted regression batch, not an independent accuracy estimate. Unit tests also exercise service routing and denied/unknown amputation.

## Verification

- 70 unit tests passed after the final prompt/schema change.
- All 14 live Arabic/English reports matched all three expected service levels, including the exact typo-containing CNC report: ambulance HIGH, fire NONE, police NONE.
- 99/100 annotated flag checks passed. Remaining limitation: one Arabic wound report asserts `digit_amputation=no` rather than leaving it unknown. It does not change service routing but is still an unsupported denial; the extractor is not semantically guaranteed.
- The regression batch preserves fire/rescue HIGH for a hand still trapped, ambulance CRITICAL for explicitly heavy uncontrolled bleeding, police CRITICAL for an ongoing knife attack near machinery, and fire HIGH for separately reported flames. A small cut with a tiny drop of blood gets the existing ambulance MEDIUM rule.
- Ollama reported context 8192 and `size == size_vram` (4001072414 bytes), consistent with full GPU allocation; saved in `eval/reports/digit-injury-gpu-status.json`.
- Full workbook/200-text evaluation and visual browser checks were not rerun. The workbook was not edited. An already-running UI process must be restarted to load prompt v10 and the schema.
