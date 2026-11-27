# NAJDA checkpoint — 2026-11-24

Current prompt **v11**, rules **v1.8-attack-victims**, 72 flags, 37 rules (draft). Attacker names are captured; a crowd at risk in an attack gets ambulance HIGH; a wound verb during a detected attack marks a stab. Known misses: glass-cut accident read as an attack; HARM-09 Arabic intermittent. New `fracture`/`head_injury` flags; gas leak in a building scores fire HIGH; live: police 20/20, digit 14/14. Police-only gaps fixed (`AMB-17`; choking, seizure and loss of consciousness now score ambulance HIGH) and owner-selected Egyptian-context rules added (`AMB-18`, `AMB-19`, `FIRE-08`, `FIRE-09`, `POL-07`, `POL-08`). Most former review-only flags now carry a draft level. A reported injury sign now implies `patient_present: yes` unless the caller denied it (`PATIENT_SIGNS` in `src/najda/rules.py`). **74 unit tests pass; no live extraction rerun.** See the November 24 entries in `CHANGELOG.md`; the sections below are historical.

## Latest: accidental finger injury routing

Prompt **v10**, rules **v1.4-digit-injury**, 69 flags, 29 rules, context 8192. Accidental digit loss now has a separate draft ambulance HIGH rule; injury alone does not establish violence, stabbing, severe bleeding or current entrapment. The exact CNC report returns ambulance HIGH, fire NONE, police NONE. **70 unit tests pass; 14/14 targeted live service-routing checks and 99/100 annotated flag checks pass.** One wound report still asserts an unsupported denial of amputation without affecting routing. Full GPU allocation was checked. Restart any running UI server. See `docs/digit-injury-fix-2026-11-19.md`; earlier sections/metrics are historical.

## November 19 industrial extension

Current prompt **v9**, rules **v1.3-industrial**, 68 flags and 28 scoring rules. Owner-selected draft HIGH routing adds ambulance/fire rescue for machinery entrapment, ambulance for chemical exposure with a reported patient, and fire/rescue for chemical spills, confined-space danger and electrical hazards. The police intentional-harm patch is preserved. **68 unit tests pass; 15/16 targeted bilingual extraction checks pass.** Arabic empty-tank inspection still falsely triggers confined-space danger. Workbook unchanged; 6/6 short-check replies schema-valid. See `docs/industrial-rules-2026-11-19.md`. Earlier metrics below are historical.

## Latest correction - police and intentional harm

Current prompt **v8**, rules **v1.2-intentional-harm**. The screenshot case now triggers police CRITICAL. Arson attempts, weapon assaults and a new threat_to_harm flag directly feed POL-01; non-emergency claims cannot cancel supported intentional-harm urgency. **63 unit tests pass; 19/20 targeted bilingual police checks matched.** An Arabic classroom hypothetical still gives a false police alert. See `docs/police-harm-fix-2026-11-19.md`. Older 200-text metrics below belong to v6 and were not rerun for this update. Restart the UI server.

## Previous checkpoint - fresh bilingual cases

Final v6 verification: **375/434** selected development checks, **162/190** held-out verification checks; **198/200** successful extractions. Only **125/200 texts** matched all annotated checks. Remaining serious-fact misses are listed in the evaluation report.

- Added 100 scenarios / 200 texts, with a 70/30 development/held-out scenario split. The workbook is unchanged. Keep `eval/seen-reports.jsonl` during migration to check future batches for repeats.
- Added 12 binary flags, including attempted arson and weapon assault, plus configurable review alerts. The original 25 urgency rules and HIGH/CRITICAL ambulance recommendations are retained.
- Prompt v5 was selected on development results: 373/434 selected checks matched versus 337/434 for the expanded-schema v2 baseline. Initial held-out result: 164/190 checks, 60/60 successful extractions. These are provisional partial annotations, not clinical accuracy.
- Current prompt v6 repairs an Arabic example corrupted by a PowerShell ASCII pipe. The same fixed dataset is rerun for verification; the original held-out result remains saved separately. No semantic tuning was performed from held-out errors.
- Local Ollama remains Qwen3 4B at 4096 context, with a 1024 output-token limit. No fine-tuning or RAG was added. Restart an existing UI server after updating.
- Final short workbook check: 6/6 schema-valid, no cleanup. Original accident/knife example still has an unsupported severe-bleeding assertion despite correct CRITICAL ambulance/police routing; this remains unresolved.
- 60 unit tests pass, including prompt schema/quote/encoding checks. See `eval/README.md` and `docs/evaluation-2026-11-18.md` for results and limitations.
- Production/UI logging, full reviewed M6 service metrics and baseline comparison, fallback, and multi-turn support remain outstanding.

## Earlier update — 2026-11-18 (before fresh-case evaluation)

- Local browser interface added: run `py -3 -X utf8 launch.py --open` or double-click `Start-NAJDA.cmd`. Includes JSON export; no automatic persistence or dispatch. Visual verification remains uncompleted because Computer Use could not establish the browser URL.
- Extractor now uses prompt v2, constrained observation-list output, strict local flag validation, and one retry for non-verbatim quotes. All-facts-cleared is an extraction error. The existing CLI and UI share this fix; restart a running UI server to load it.
- The owner's misspelled mixed accident/knife report now returns ambulance CRITICAL and police CRITICAL with exact evidence; fire has no matching rule. A semantic error remained: unspecified bleeding was marked severe, so these results are not validated triage accuracy.
- Latest short workbook check: 6/6 schema-valid replies, 0 flags cleared. Workbook unchanged. See `TRANSFER.md` for moving the interface/project; older Desktop extractor copies and M4 archives do not contain this update.
- Current unit suite: **46 tests passed**, including the misspelled mixed-report regression, observation-list validation and retry/error behavior.
- Full M5 append-only records/logging and later evaluation/fallback milestones are still outstanding; the UI does not make them complete.

Saved after implementing the M3 evidence validator and M4 configurable advisory rules.

## Resume here

Read `README.md`, `docs/build-plan.md`, `docs/rules-decisions.md` and `docs/verification-2026-11-17.md` before editing. The next planned milestone is **M5: full output record, dispatcher card, CLI and append-only local logging**, followed by M6 evaluation. The current `najda.rules` CLI is an M4 scoring interface, not the full M5 record contract.

## Fixed decisions

- Inference stays local through Ollama at `127.0.0.1:11434`, using `qwen3:4b-q4_K_M`, context 4096. Last checked fully on GPU on the RTX 3060 Laptop (6 GB VRAM).
- The LLM extracts facts and exact evidence quotes; configured code assigns service levels. Recommendations remain advisory, with no automatic dispatch or unit assignment.
- Owner selected ambulance sending recommendations at **HIGH and CRITICAL**, configured in `config/rules.yaml`.
- Preserve `Final V_1.xlsx`. It contains 110 accepted proposals and 24 unreviewed invented scenarios. Its SHA-256 is `3044B16F0AC1A0D88906F890D7F4C4219B4CC9D72076DFB7EF3AD11529F3F35E`.
- Do not equate unknown with no. Rule status remains draft; accepted row labels do not establish qualified rubric approval.

## Implemented and checked

- Installed `src/najda/extract.py` now has `verify_evidence()`. Known flags with quotes missing verbatim from the original report are cleared to unknown. The Desktop copy was not changed and lacks this addition; do not copy it over the installed file without comparing versions.
- 25 configurable rules, 85 alternatives, rubric recommendation strings, fired rule IDs, evidence, review reasons and English/Egyptian Arabic questions.
- Short workbook run: **6/6 schema-valid replies**, one report/flag cleaned (`SIM-002 en: victim_count`).
- **32 unit tests passed**, including ten manually specified workbook examples and all rule alternatives/overrides.
- English and Egyptian Arabic extraction-to-scoring checks completed locally. Arabic example omitted the building flag, preventing the police cordon rule from firing; extraction completeness remains a known limitation.
- Workbook hash unchanged. Existing Windows workbook-handle leak on validation errors fixed.

## Evaluation still outstanding

The owner's earlier full run produced 268/268 schema-valid replies after clearing 109 flags across 37 reports. These are historical format-compliance counts; this session did not repeat the full run or establish extraction accuracy. The ten policy fixtures are not independently reviewed gold annotations. SIM-002 police and SIM-003 ambulance disagree with accepted workbook labels under the current plan-derived rules; details and unsupported rubric cases are in `docs/rules-decisions.md`.

## Commands (from this folder)

```powershell
py -3 -X utf8 -m unittest discover -s tests -v
py -3 -X utf8 -m najda.extract --workbook ".\Final V_1.xlsx" --limit 3
py -3 -X utf8 -m najda.rules --text "He is not responding when I speak to him."
```

If the Windows `py` alias is inaccessible in the sandbox, the last resolved interpreter was `C:\Users\sushi\AppData\Local\Python\pythoncore-3.14-64\python.exe`. Verify availability rather than changing the environment unnecessarily.
