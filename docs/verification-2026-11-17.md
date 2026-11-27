# NAJDA M3/M4 verification — 2026-11-17

Implemented and checked in `najda-triage`. The original handoff plan and existing code were read before edits. Neither the installed extractor nor `C:\Users\sushi\Desktop\extract.py` contained the described `verify_evidence()` function; it was added to the installed module. The Desktop source was not modified.

## Measured in this session

| Check | Observed result |
| --- | --- |
| `py -3 -X utf8 -m najda.extract --workbook ".\Final V_1.xlsx" --limit 3` | Exit 0; **6/6 schema-valid replies**; one report, one flag cleared (`SIM-002 en: victim_count`) |
| Unit suite: `python -X utf8 -m unittest discover -s tests -v` | **32 tests passed**; includes all 25 rules and 85 alternatives, overrides, unknown/denial distinctions, malformed config, exact evidence, Windows file cleanup and ten manually specified workbook examples |
| Workbook review status | **110 proposals: Accept; 24 invented scenarios: unreviewed** |
| Workbook preservation | Before/after SHA-256 identical: `3044B16F0AC1A0D88906F890D7F4C4219B4CC9D72076DFB7EF3AD11529F3F35E` |
| Ten rule-fixture texts | Each matches its workbook English report exactly; fixture flags are developer-authored policy tests, not qualified gold annotations |
| Ollama `/api/ps` after checks | `qwen3:4b-q4_K_M`, context **4096**, model `size == size_vram > 0` (fully on GPU) |
| Sending threshold | Owner selected **HIGH and CRITICAL**, stored as `ambulance_send_threshold: HIGH` |

The Windows `py` alias required an approved run outside the sandbox. Subsequent unit tests and local integration checks used its resolved Python 3.14 executable. Inference remained on `127.0.0.1:11434`; no reports or labels were sent to a cloud model.

## Local end-to-end examples

- English: `He is not responding when I speak to him.` → ambulance CRITICAL via `AMB-02`, fire NONE, police NONE. Exact report quote retained; no cleanup. Advisory result required review under the draft policy.
- Egyptian Arabic: `في نار في البيت وفي ناس محبوسة جوه.` → ambulance CRITICAL and fire CRITICAL with exact Arabic evidence. The extractor cleared `smoke_visible` and omitted `location_type`, so police was NONE rather than the MEDIUM cordon rule that a building flag would trigger. This is a concrete extraction-completeness limitation, not a successful accuracy result. Questions appeared in Egyptian Arabic.

## What these checks do not establish

The earlier **268/268**, **109 cleared flags across 37 reports** are the owner's reported historical full-run results before this exact-quote check. The full run was not repeated here. Neither those figures nor today's 6/6 measures semantic extraction accuracy. Verbatim evidence establishes text presence, not correct negation, interpretation, completeness or chronology.

The rule tests establish conformance to the configured prototype policy, not clinical or dispatch validity. The ten examples include two documented accepted-label disagreements (SIM-002 police and SIM-003 ambulance). The rubric remains explicitly draft; accepted labels do not establish qualified rubric approval. No new baseline, under-triage/critical-miss analysis, language-agreement score or latency distribution was measured.

Data remains small, partly translated/adapted from non-Egyptian sources, and contains no real Egyptian calls. Invented police/multi-service scenarios are unreviewed. Recommendations remain advisory research output and are not validated for live emergency use.

M3 and the M4 engine/tests are implemented. Next milestones are the full M5 output record/card and append-only local logging, then M6 service/extraction evaluation. The current scoring CLI does not implement the later baseline fallback, multi-turn state, or full gap-ranking/question generation. See [policy decisions and representational gaps](rules-decisions.md).
