# Changelog

## November 24: spills are burns, not falls (prompt v11)

"كنت بعمل شاي ووقع علي رجلي" (hot tea spilled on my leg) was extracted as fall + head_injury. `verify_evidence` now also clears `head_injury` unless its quote mentions a head (دماغ/راس/رأس/head), and reports it as unsupported. The fall and burn definitions now say that something spilling ON a person is a burn, not a fall. The "مبيردش" prompt example was replaced by a hot-tea spill (still 12 examples). Live: the tea report gives burn_or_scald + patient_present, 3/3 runs. Digit fixture 14/14 levels, 98/100 flags; police fixture 20/20; owner/probe reports 16/17 (one schema-invalid reply for "هولع البوتاجاز"). 79 unit tests pass.

## November 24: caller who is the patient (rules v1.9-caller-patient)

"الاكل وقف في زوري وقعدت اكح لحد ما اغمي عليا" scored CRITICAL via `AMB-03` (choking + lost consciousness), but the caller is the patient and is talking. New `caller_is_patient` flag. When it is yes and responsiveness is unknown, scoring sets `responds_to_voice: yes`. The safety net also sets it from first-person fainting (اغمي عليا، فقدت الوعي، I passed out). `AMB-03` now requires unknown responsiveness and adds a review question; no response still scores CRITICAL via `AMB-02`. Live: the owner report scores ambulance HIGH (`AMB-08`) and "اخويا ... أغمى عليه" scores CRITICAL, 3/3 runs each. Police 19/20, probes 14/16 (2 schema-invalid model replies). 78 unit tests pass.

## November 24: crime-word safety net

The owner's reworded report ("ماسك مطوه معور واحد تاني في وشو وهو بينزف جامد ... بيقول هايولع في الشارع") scored police NONE: the model kept only the bleeding. `crime_backstop` in `rules.py` now fills only unknown flags from unmistakable Egyptian words, quoting the exact word and skipping negated mentions (مش، مفيش، محدش، بدون…). Street weapons (مطوة، سنجة، شومة، ساطور، مسدس، خرطوش، سلاح) set `weapon_present`. A street weapon plus a wound word (عوّر/معوّر/طعن) sets `weapon_assault` and `gunshot_or_stab`. Third-person burn threats (هيولع/هايولع/عاوز يولع/بيحاول يحرق…) set `arson_attempt`; first-person "هولع البوتاجاز" does not. Each inference is listed in the notes. Live qwen3:4b: both owner wordings give ambulance CRITICAL, police CRITICAL, fire MEDIUM, 6/6 runs. Police fixture 19/20 (HARM-09 intermittent). Remaining model-only misses: the glass-cut accident read as an attack, and occasional schema-invalid replies. 77 unit tests pass.

## November 24: weapon attacks, attacker names, victims at risk (rules v1.8-attack-victims)

Owner report: "فيه واحد ماسك مطوه ومعور واحد في مشو ... اسمو ابراهيم برهومه". The switchblade, the slash and the name were missed. New `suspect_name_given` flag: a stated attacker name appears in the notes and changes no level. The weapon definition and prompt now list street weapons (مطوة، سنجة، شومة). Owner policy for ambulances in attacks: a victim already hurt gets an ambulance (existing rules); one person threatened and unhurt stays police-only; several/many people or a crowd at risk get ambulance HIGH, staged nearby (`AMB-20`). The 4B model detected the attack reliably but the slash only intermittently. So scoring now marks `gunshot_or_stab` itself when the model found an attack (`weapon_assault`/`violence_in_progress`) and the caller used a wound verb (عوّر/معوّر/طعن), quoting that word. The parser no longer treats an `unknown` duplicate as conflicting with a known value. Live qwen3:4b: the owner report scores ambulance CRITICAL, police CRITICAL, fire MEDIUM, with the name in the notes. Police fixture 19/20 (HARM-09 Arabic hypothetical, intermittent). Digit fixture 13/14 levels: one schema-invalid reply. Probe reports 11/12: "اتعورت من الإزاز" (glass cut) is still extracted as a weapon attack. All 76 unit tests pass. Prompt edits now trade one report against another on this model; further gains need fine-tuning or a larger model.

## November 24: owner screenshot fixes (prompt v11, rules v1.7-injury-flags)

Four owner reports were misread. "صبعي اتكسر" was extracted as an amputation. "البيت اتحرق بس انا خرجت" was extracted as arson, which sent police CRITICAL, and the flames were missed. A gas pipe leaking inside a home scored only fire MEDIUM. "وقعته من على السرير على دماغه وحاسس بدوخة" was extracted as severe pain or sudden weakness. Live checks also found a hit-and-run extracted as violence with a weapon. New flags `fracture` and `head_injury` score ambulance MEDIUM (`AMB-11`) and ambulance HIGH for an infant (`AMB-10`). A gas leak inside a building scores fire HIGH (`FIRE-04`). Definitions now separate a wound or break from amputation, a fire from arson, a vehicle from a weapon, the caller alone from everyone out, dizziness from pain or weakness, and joking around from a joke report. Hypothetical threats are not threats. Prompt v11 swaps 3 simple examples for a hit-and-run, a flat fire and a fall onto the head, staying at 12 examples. Live results on qwen3:4b: the 8 owner/probe reports all route correctly; digit fixture 14/14 levels and 98/100 flag checks; police fixture 20/20, including the HARM-09 hypothetical that failed before. All 74 unit tests pass. Restart the UI server.

## November 24: Egyptian-context rules (rules v1.6-egypt-context)

Owner-selected drafts, informed by CAPMAS road-crash figures and recurring gas-cylinder and building-collapse incidents, not a validated dispatch protocol. Crashes: police HIGH for any pedestrian hit (drivers often flee), a crash drawing a crowd, a multi-victim crash or a structural collapse (`POL-07`). A crash or pedestrian impact with several/many victims scores ambulance CRITICAL (`AMB-19`). Disasters: explosion or collapse adds ambulance HIGH (`AMB-18`). Explosion adds police MEDIUM (`POL-08`). Outdoor drowning or outdoor electrocution adds fire/rescue HIGH (`FIRE-08`); outdoor drowning also adds police MEDIUM. Former review-only flags: suspicious package scores police HIGH plus fire MEDIUM. Stalking/harassment scores police MEDIUM. Arson attempt, lift entrapment and flooding score fire MEDIUM (`FIRE-09`). Bleeding in pregnancy scores ambulance HIGH. Animal bite, heat exposure and blood-sugar problems score ambulance MEDIUM. Explosion, collapse and multi-victim ambulance rules respect an explicit "nobody hurt" and add a review when injuries are not mentioned. A crash into water (car into a canal) adds fire/rescue HIGH and police HIGH. When `patient_present` is unknown but an injury sign from the `POL-03` list is reported, scoring now sets it to yes with that quote and a note, so the dispatcher is not asked "Is anyone hurt?" after the caller said so. An explicit "no" is never overridden. `POL-03` shrank to one injury clause plus the crash-into-water clause. Not adopted: police on every crash. 36 rules; all 74 unit tests pass. No live extraction rerun.

## November 24: police-only routing gaps (rules v1.5-cross-service)

A crash or pedestrian impact with a reported patient fired police `POL-03` but no ambulance rule, and choking, seizure or loss of consciousness after a crash scored police only. New `AMB-17` (HIGH) covers a reported patient after a crash, pedestrian impact, violence in progress or weapon assault. `AMB-08` now also matches lost_consciousness, seizure_or_stiffness and choking. `AMB-11` (MEDIUM) now also matches electric_shock and labour. `POL-02` now matches gunshot_or_stab. Violence, threats or a weapon with no reported patient still score ambulance NONE, plus the scene-safety note; arson with no flames still scores fire NONE. All 72 unit tests pass. No live extraction rerun.

## November 19: web analysis failure diagnostics

The connection badge now says Ollama is connected and Qwen is installed; it does not imply successful inference. The status endpoint shares the extractor's 8192 context setting and includes the prompt version. Analysis errors distinguish rejected model output, timeout, model request failure and validation failure without exposing raw replies. The screenshot wording with a trailing space (87 characters) reproduced the failure: the first reply corrupted an evidence quote and the retry copied prompt definitions into evidence until reaching the output limit. Shorter retry instructions now recover with exact quotes; schema/evidence validation remains unchanged. All 72 unit tests passed. Browser inspection timed out; live API verification was used. This fixes completion, not semantic accuracy: the model still interprets the reported heart condition as chest pain, which the report does not explicitly state.

## November 19: accidental finger injury routing

Prompt v10 separates accidental cuts/digit loss from entrapment, severe bleeding and deliberate violence. Added `digit_amputation`, draft ambulance-only HIGH rule `AMB-16`, and bilingual review questions; rules v1.4-digit-injury. Context increased to 8192, verified fully allocated on GPU. 70 unit tests pass; 14/14 targeted live reports match expected service levels, with 99/100 annotated flag checks correct. One unsupported denial remains. See `docs/digit-injury-fix-2026-11-19.md`. Restart existing UI processes; older metrics below are historical.

## November 19 industrial extension

Current prompt **v9**, rules **v1.3-industrial**, 68 flags and 28 scoring rules. Owner-selected draft HIGH routing adds ambulance/fire rescue for machinery entrapment, ambulance for chemical exposure with a reported patient, and fire/rescue for chemical spills, confined-space danger and electrical hazards. The police intentional-harm patch is preserved. **68 unit tests pass; 15/16 targeted bilingual extraction checks pass.** Arabic empty-tank inspection still falsely triggers confined-space danger. Workbook unchanged; 6/6 short-check replies schema-valid. See `docs/industrial-rules-2026-11-19.md`. Earlier metrics below are historical.

## November 19 owner correction: intentional harm routes to police

`POL-01` now also matches arson_attempt, weapon_assault and the new threat_to_harm flag at CRITICAL. A non-emergency claim cannot override supported intentional harm. This supersedes the earlier review-only treatment of those two new incident flags. Prompt v8, 63 passing unit tests, and 19/20 targeted bilingual local checks; one Arabic hypothetical false positive remains. See `docs/police-harm-fix-2026-11-19.md` (from the project root) for scope and evidence.


## 2026-11-19 - Prompt encoding repair

- Packaging review caught one Arabic example in v5 replaced with question marks by a PowerShell ASCII pipe. Prompt v6 restores the intended text, with no other prompt changes. A test rejects this corruption. The frozen development and held-out sets are rerun for verification; original results are preserved and the rerun is not a new unseen batch.

## 2026-11-18 - Fresh bilingual evaluation and new review flags

- Added 100 distinct scenarios in English and Egyptian Arabic (200 texts), grouped into 70 development and 30 held-out scenarios before inference. Includes 20 attempted-arson/weapon-assault scenarios. Annotations are provisional and cover selected flags, not independently reviewed service urgency.
- Added 12 binary flags with configurable review alerts and bilingual questions. Existing 25 scoring rules and the HIGH ambulance threshold are unchanged. No model weights were trained.
- Added local evaluation with raw replies from every attempt, immutable per-run files, dataset/source/model hashes, partial-check metrics and a persistent no-repeat registry. Original workbook preserved.
- Compared expanded-schema v2, v3, v4 and v5 on the same development split. Selected v5 before held-out inference: 373/434 selected checks matched versus 337/434 at baseline; annotated critical-rule trigger misses fell from 9/32 to 5/32. Residual errors remain.
- Fixed repeated-agreement handling, explicit unknown normalization and specific feedback for conflicting observations. Evidence-first output, clearer uncertainty/overlap examples and a 1024-token response bound retain strict quote verification and failure handling.
- 60 unit tests passed. See `docs/evaluation-2026-11-18.md` for the final held-out run and limits.

## 2026-11-18 — Mixed reports and evidence repair

- Reproduced the owner's misspelled ring-road report: the model corrected evidence spelling, missed responsiveness/weapon flags, and all observations were cleared. No scoring rule could then fire.
- Prompt v2 preserves typos and uses a constrained array of named observations on the Ollama wire. The application still returns the same Flags object; local validation rejects unknown names, invalid per-flag values and duplicate observations. This avoids forcing extraction into the fixed object-property order.
- Evidence mismatch now uses the existing single retry. Unsupported quotes still clear to unknown; if cleanup removes all facts, extraction returns an error instead of an empty successful assessment.
- NONE recommendations now say no rule matched and ask for dispatcher confirmation. No urgency thresholds or scoring conditions changed.
- Exact report now yields ambulance CRITICAL (`not responding`) and police CRITICAL (`man with a knive`), with fire NONE. Remaining semantic issue observed: the model also marked unspecified bleeding as severe. Verbatim quotes do not prove correct interpretation.
- Short bilingual workbook check: 6/6 schema-valid replies, no cleanup in this run. Full accuracy evaluation remains outstanding.
- Local browser UI, Windows launch/setup scripts and JSON export are included. Browser visual verification was previously blocked by the Computer Use URL safeguard; do not claim it passed.

## 2026-11-17 — M3 evidence checks and M4 advisory rules

- Found that both the installed and Desktop extractors lacked `verify_evidence()`. Added exact original-text substring verification after parsing/cleanup, preserving known categorical values and denials. Missing quotes reset to unknown and are included in existing cleanup counts.
- Added 25 configurable service rules, strict YAML config validation, rubric recommendation text, fired IDs, supporting quotes, overall level, cross-service notes and review reasons. Added `python -m najda.rules` for local extraction-to-scoring and deterministic `--flags` scoring.
- Confirmed ambulance recommendation threshold HIGH with the owner. Recommendations remain advisory; no dispatch or unit assignment is performed.
- No flag schema or model/prompt changes. Inference remains Qwen3 through loopback Ollama with 4096 context.
- Fixed an existing Windows workbook handle leak on validation failure by explicitly owning and closing the read-only source handle. Workbook contents are unchanged.
- Added evidence, configuration, rule/override and ten workbook-fixture tests. Recorded policy gaps and accepted-label discrepancies without altering the workbook.
- M5 full records/cards/logging, M6 accuracy evaluation, M7 model comparison, M8 fallback and M9 multi-turn support remain separate milestones.
