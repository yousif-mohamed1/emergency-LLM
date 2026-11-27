# Police routing correction - November 19, 2026

The owner clarified that violence and intentional harm to people must trigger police, after showing a report about a man holding a cylinder, intending to ignite a street, while people cannot leave.

## Cause and change

The screenshot transcription reproduced the defect: prompt v6 extracted `arson_attempt=yes` with a verbatim quote, but rules v1.1 only used that flag for review. All services scored NONE. This was a missing police condition, not a missing arson observation. See `eval/reports/police-harm-before.json`.

Rules **v1.2-intentional-harm** extend the existing CRITICAL `POL-01` alternatives to include `arson_attempt`, `weapon_assault`, and the new `threat_to_harm` flag. Existing ongoing-violence and death-threat triggers remain. Physical threats do not need to mention killing. The schema now has 64 flags. An accidental injury alone does not establish intentional harm; other existing traffic/crime rules still apply.

A non-emergency claim cannot cancel matched urgency when supported ongoing intentional-harm flags are present. The contradiction requires human review. The existing scene-safety note covers the new triggers. Other non-emergency behavior remains unchanged.

Prompt **v8** describes current harm versus hypothetical questions, and ordinary equipment versus objects used as weapons. Known facts still require exact original quotes. No word-based detector bypasses extraction, and no report leaves local Ollama. Ambulance/fire scoring conditions and the HIGH ambulance threshold were not changed. Recommendations remain advisory and the policy is still draft.

## Verification

- 63 unit tests passed, including every configured rule alternative, unsupported-quote rejection, denials/unknowns, accidental injury, the screenshot arson quote, and non-emergency/violence contradictions.
- 10 focused scenarios in both languages (20 texts) ran through the UI's shared analysis function with local Qwen: **19/20 police-level matches** for prompt v8. This is targeted development regression, not independent clinical validation.
- The screenshot transcription now gives **police CRITICAL** in both English and Egyptian Arabic. A 70-character Arabic variant with a trailing space was also checked. Logs: `eval/reports/police-harm-v8.jsonl` and `eval/reports/police-screenshot-v8.json`.
- Current physical threats, punching, weapon attacks and attempted arson all trigger police in these tests. Cylinder delivery, accidental scalding and a nonviolent gas leak do not trigger police in the tested variants.
- **Remaining failure:** HARM-09 in Egyptian Arabic, a classroom hypothetical explicitly saying no incident is happening, still generates false intentional-harm observations and police CRITICAL. The English version passes. Exact quotation does not establish semantic correctness.
- The original 200-text benchmark was not rerun for v8. Its v6 results remain historical and must not be presented as validation of this new prompt/policy.

Restart an existing NAJDA server and refresh the page to load the new code. Exported results should show prompt v8 and rules v1.2-intentional-harm. The older evaluation ZIP does not include this correction; the new police-fix ZIP does.

## Live interface verification

Started the updated loopback server at http://127.0.0.1:8765 and submitted the 70-character screenshot variant through GET /api/status and authenticated POST /api/analyze. The actual HTTP result used prompt v8 and rules v1.2-intentional-harm and returned police CRITICAL. See `eval/reports/police-live-ui-v8.json`. Browser visual layout was not rechecked.
