# NAJDA text triage module: build plan for agent handoff

Nov 16, 2026 · @Prime Empire

## 1. Purpose and scope

Build a local module that reads one emergency report as text and tells a human dispatcher how urgent it is for each of three services: ambulance, fire and police. This document is the full brief for the agent that will build it.

**In scope**

- Input: a caller's report as text, in Egyptian Arabic or English. Later this text will come from a speech-to-text step.
- Output: for each service, an urgency level, a recommendation, the caller's words that justify it, and one or two questions the dispatcher should ask.
- An evaluation harness that measures the module on the project's labelled reports.

**Out of scope**

- Choosing or assigning units. The dispatcher does that after reading the recommendation.
- Dispatching anything automatically.
- Speech-to-text, the computer-vision module and the in-ambulance vitals model. They are separate modules that will plug into the same output contract (section 7).
- Fine-tuning a language model. The first version uses prompting plus rules.

## 2. Constraints

These come from the project owner and are fixed unless he changes them.

| Constraint | What it means for the build |
| --- | --- |
| Runs locally | No report text may be sent to a cloud model. Use a local model server (Ollama). |
| Advisory only | The module recommends. A human dispatcher decides and assigns units. |
| Three services | Ambulance, fire and police are scored separately. One incident can need several. |
| Egyptian dispatch practice | An ambulance is sent only for a real, serious case. This is a policy threshold on the ambulance line, kept in an editable config, not baked into the model. |
| Language | Egyptian Arabic first, English second. Callers use dialect, not formal Arabic. |
| Later inputs | Vision (scene images) and vitals (from the ambulance) will be added. Call audio will be transcribed by an external service. |

**Target machine**

| Part | Spec |
| --- | --- |
| Laptop | ASUS ROG Strix |
| CPU | AMD Ryzen 7 6800H |
| GPU | NVIDIA GeForce RTX 3060 Laptop, 6 GB VRAM |
| System RAM | Not confirmed (open question, section 12) |
| Operating system | Not confirmed (open question, section 12) |

The 6 GB of VRAM is the binding limit. It decides the model size in section 8.

## 3. Current state

A first attempt exists and performs badly, mainly because of the data. Three files carry the history.

| File | What it is |
| --- | --- |
| `npl-egybert.ipynb` | The first attempt: word-statistics models and a frozen EgyBERT model predicting one priority label. Keep it as the baseline. |
| `NAJDA-SIMSAMU-Pilot2.xlsx` | The original data. Do not edit it. |
| `NAJDA-Pilot2-three-service-relabel.xlsx` | The original plus four new sheets with a draft rubric and draft three-service labels. Work from this one. |

**Baseline results from the notebook** (five-fold, grouped by incident, 198 report texts)

| Model | Accuracy | Note |
| --- | --- | --- |
| Always the most common class | 29.3% | Floor |
| TF-IDF + logistic regression, both languages | 54.0% | 17 of 102 urgent texts ranked below HIGH |
| TF-IDF + linear SVM, Arabic only | 58.6% | Best on Arabic |
| Frozen EgyBERT + logistic regression, Arabic only | 48.5% | Worse than the simpler model |

**The data**

- 110 bilingual rows: 50 adapted from French emergency-call simulations, 30 road reports, 30 home reports. 99 rows are marked Reviewed, covering 92 distinct incidents. Rows ending in `-B` are later updates to the same call.
- Reports are clean drafts of one to three sentences. Real transcripts will be longer and noisier.
- None of it is real Egyptian call data.

**Why the old labels cannot be used as they are**

- The workbook has no rubric and the rationale column is empty on every row.
- Labels follow the incident type, not the reported condition. All 12 pedestrian rows are CRITICAL regardless of detail.
- Some dangerous cases are labelled low. HOME-023, an unresponsive toddler found in a pool, is LOW.
- One label mixes three different services.

**The new sheets** in the relabel workbook. In pandas, read each with `header=3`.

| Sheet | Contents | Status |
| --- | --- | --- |
| `Rubric (draft)` | Five urgency levels for each service, with signs and a recommendation | Draft, not approved |
| `Relabel proposal` | All 110 rows with `Ambulance`, `Fire`, `Police`, `Overall`, `Reason`, `Reviewer decision`, `Reviewer note` | Draft, 0 of 110 reviewed |
| `New scenarios (draft)` | 24 invented reports: 15 police, 6 multi-service, 3 hoax or empty | Draft, invented, not reviewed |
| `Relabel summary` | Counts and review progress | Formulas |

Against the 103 rows that had an old label, the draft keeps 53, raises 34 and lowers 16. The draft labels were written by an AI assistant with no medical, fire or police qualification. Treat them as proposals until a qualified person fills the reviewer columns.

## 4. Architecture

The language model only extracts facts. Plain code decides the urgency. This split keeps every decision explainable and lets the owner change policy without touching the model.

1. **Normalise.** Clean whitespace and Unicode in the report. Keep the original text for quoting.
2. **Extract.** The local model reads the report and fills a fixed flag schema (section 5). It returns facts and quotes, never an urgency level.
3. **Validate.** Code checks that the reply matches the schema and that every quote appears in the report. A flag whose quote is missing is reset to `unknown`.
4. **Score.** A rules engine maps flags to an urgency level for each service, using a rule table loaded from a config file (section 6).
5. **Find gaps.** Code lists the unknown flags that could change a level and turns the top one or two into questions.
6. **Build the card.** Code assembles the output record (section 7) and a short dispatcher card: three service lines, the recommendation, the evidence and the questions.
7. **Log.** Every input, raw model reply, final record and, later, the dispatcher's actual decision is stored locally.

**When a new caller turn arrives**, run steps 1 to 6 again on the whole conversation so far and emit an updated record. Levels may go up or down as facts arrive.

**When the model fails** (server down, invalid reply twice, or timeout), fall back to a keyword red-flag list plus the baseline classifier, set `needs_human_review` to true, and say so on the card.

## 5. Flag schema

Every flag is one of `yes`, `no` or `unknown`, and `unknown` is the default. A flag may be `yes` or `no` only if the caller said so, and it must carry the caller's exact words as evidence. Define the schema as a Pydantic model.

| Group | Flags |
| --- | --- |
| Patient state | `breathing_absent`, `breathing_difficulty`, `responds_to_voice`, `lost_consciousness`, `severe_bleeding`, `minor_bleeding`, `chest_pain`, `seizure_or_stiffness`, `sudden_weakness_or_speech_change`, `choking`, `severe_pain` |
| Cause | `road_crash`, `pedestrian_struck`, `high_speed_or_highway`, `fall`, `fall_from_height`, `burn_or_scald`, `poison_or_overdose`, `caustic_or_battery_swallowed`, `submersion`, `electric_shock`, `labour`, `gunshot_or_stab` |
| People | `patient_present` (is anyone hurt or unwell at all), `age_group` (infant, child, adult, elderly, unknown), `victim_count` (one, several, many, unknown) |
| Fire and hazard | `flames_visible`, `smoke_visible`, `explosion`, `gas_or_fuel_leak`, `suspected_carbon_monoxide`, `people_inside_or_trapped`, `person_inside_not_answering`, `everyone_out`, `in_tunnel`, `structure_collapse`, `location_type` (building, vehicle, outdoors, unknown) |
| Police | `violence_in_progress`, `weapon_present`, `threat_to_kill`, `crime_in_progress`, `hit_and_run`, `road_blocked_or_hazard`, `dangerous_driver`, `missing_person`, `vulnerable_person_at_risk`, `large_crowd` |
| Report quality | `first_hand` (caller sees it), `location_given`, `has_usable_detail`, `not_an_emergency` |

Each flag is stored as an object with three fields:

```json
{"value": "yes", "evidence": "مش بترد عليا", "said_by_caller": true}
```

Rules for the schema:

- `evidence` must be copied word for word from the report, in the report's language.
- A denial counts. "He didn't pass out" sets `lost_consciousness` to `no` with that sentence as evidence.
- A caller's impression is still evidence. "I don't think he's breathing" sets `breathing_absent` to `yes`.
- Add a flag only when a rule needs it. Record every addition in the changelog.

## 6. Scoring rules

Rules live in a config file (`rules.yaml`), not in code, so the owner can change policy without a developer. The source of truth for their content is the `Rubric (draft)` sheet once it is approved.

**How scoring works**

- Levels are ordered: NONE, LOW, MEDIUM, HIGH, CRITICAL.
- Each rule names a service, a condition on flags and a level. A service's level is the highest level among its matching rules. If none match, it is NONE.
- The overall priority is the highest of the three service levels.
- `unknown` never counts as `no`. A rule may only fire on `yes` or `no`.
- Each fired rule is recorded with its id, so the card can show why.

**Starter rules** (taken from the draft rubric; extend from the sheet)

| Service | Condition | Level |
| --- | --- | --- |
| Ambulance | `breathing_absent` is yes | CRITICAL |
| Ambulance | `responds_to_voice` is no | CRITICAL |
| Ambulance | `choking` is yes and `lost_consciousness` is yes | CRITICAL |
| Ambulance | `severe_bleeding` is yes, or `gunshot_or_stab` is yes | CRITICAL |
| Ambulance | `pedestrian_struck` is yes and `high_speed_or_highway` is yes | CRITICAL |
| Ambulance | `people_inside_or_trapped` is yes with fire or collapse | CRITICAL |
| Ambulance | `person_inside_not_answering` is yes with fire or smoke | CRITICAL |
| Ambulance | `chest_pain`, `breathing_difficulty`, `sudden_weakness_or_speech_change`, `poison_or_overdose`, `caustic_or_battery_swallowed`, `submersion` or `fall_from_height` is yes | HIGH |
| Ambulance | `road_crash` or `pedestrian_struck` is yes and patient state is unknown | HIGH |
| Ambulance | `age_group` is infant and any cause flag is yes | at least HIGH |
| Ambulance | `burn_or_scald`, `fall`, `severe_pain` or `minor_bleeding` is yes, with no higher rule | MEDIUM |
| Fire | Flames or smoke, with `people_inside_or_trapped` yes or `everyone_out` not yes in an occupied building | CRITICAL |
| Fire | `road_crash` with flames, or any fire with `in_tunnel` yes, or `structure_collapse` yes | CRITICAL |
| Fire | `flames_visible` yes and `everyone_out` yes, or `explosion` yes, or `gas_or_fuel_leak` yes after a crash | HIGH |
| Fire | `gas_or_fuel_leak` yes without fire, or `suspected_carbon_monoxide` yes | MEDIUM |
| Police | `weapon_present`, `violence_in_progress` or `threat_to_kill` is yes | CRITICAL |
| Police | `crime_in_progress`, `hit_and_run`, `dangerous_driver`, `missing_person` or `vulnerable_person_at_risk` is yes | HIGH |
| Police | `road_crash` yes with any injury flag, or `road_blocked_or_hazard` yes on a highway or in a tunnel | HIGH |
| Police | Active fire in a building or on a road (traffic and cordon) | MEDIUM |

**Cross-service rules**

- If police is CRITICAL for violence or a weapon, add the note "ambulance to wait nearby until the scene is safe".
- If `has_usable_detail` is no or `location_given` is no, do not lower any level. Set `needs_human_review` and put the missing item first in the questions.
- If `not_an_emergency` is yes, all services are NONE and the card says so.

**Recommendation text** comes from the rubric's recommendation column, looked up by service and level. The ambulance threshold (which level means "send") is one config value.

## 7. Output contract

Every module in the wider pipeline emits the same record, so a later fusion step can combine text, vision and vitals without special cases. This module sets `source` to `text`.

```json
{
  "incident_id": "string",
  "source": "text",
  "turn": 1,
  "timestamp": "2026-11-16T15:41:00+02:00",
  "language": "ar-EG",
  "services": {
    "ambulance": {"level": "CRITICAL", "recommendation": "Send now.", "rules_fired": ["AMB-02"]},
    "fire":      {"level": "NONE",     "recommendation": "No fire service.", "rules_fired": []},
    "police":    {"level": "NONE",     "recommendation": "No police.", "rules_fired": []}
  },
  "overall_level": "CRITICAL",
  "flags": {"responds_to_voice": {"value": "no", "evidence": "مش بيصحى من النوم", "said_by_caller": true}},
  "questions_to_ask": ["هو بيتنفس؟"],
  "notes": [],
  "needs_human_review": false,
  "review_reasons": [],
  "model": {"name": "string", "prompt_version": "v1", "rules_version": "v1", "fallback_used": false},
  "latency_ms": 0
}
```

Contract rules:

- `level` is always one of the five level names.
- `flags` lists only flags that are `yes` or `no`. Anything absent is `unknown`.
- `questions_to_ask` holds at most two questions, in the caller's language.
- Records are append-only. A new caller turn produces a new record with `turn` increased; old records are never changed.
- Vision records will later be able to raise any service. Vitals records arrive after dispatch and update only the ambulance line, for the receiving hospital.

## 8. Model and runtime

Run a small quantised model through Ollama, entirely on the laptop's 6 GB GPU. The model is chosen by testing on this project's own reports, not from public leaderboards.

**Size budget**

- The model weights plus its working memory must fit in about 5 GB, leaving headroom on a 6 GB card.
- That means a 4-bit quantised model of roughly 4 to 8 billion parameters. These sizes are approximate; measure them.
- After loading, run `ollama ps` and confirm the model is 100% on GPU. If part of it spills to CPU, choose a smaller model or a shorter context.

**Candidates to compare** (verify the exact model tags in the Ollama library at build time; do not assume them)

| Family | Why test it |
| --- | --- |
| Qwen, about 8B | General multilingual model with Arabic support |
| Gemma, about 4B | Small, leaves the most VRAM headroom |
| Fanar or Jais, smallest available size | Built for Arabic; test only if a size fits the budget |

Check each model's licence before choosing. The owner may use this commercially, and the EgyBERT model in the old notebook is non-commercial.

**Settings**

- Pass the Pydantic schema's JSON schema in the `format` parameter of the chat call, and validate the reply with Pydantic. ([Ollama: structured outputs](https://registry.ollama.ai/blog/structured-outputs))
- Temperature 0 and a fixed seed, for repeatable output.
- Context length 4096 tokens to start. Raise it only if multi-turn transcripts need it and VRAM allows.
- Keep the model loaded between calls (`keep_alive`) so each report does not pay the load time.
- If the model has a thinking mode, test with it off first; it adds delay.
- One retry on an invalid reply, then the fallback path.

**Speed target** (proposed, to confirm with the owner): a full record within 5 seconds for a three-sentence report, measured on this laptop.

**Privacy note.** Running the model locally keeps report text on the machine. The planned external speech-to-text service would still send call audio out. Raise this with the owner; a local speech model is the alternative.

## 9. Prompt design

The prompt asks for extraction only. It must never ask the model for an urgency level, because levels come from the rules.

**System prompt contents**

1. The role: "You read an emergency caller's report and record which facts the caller stated."
2. The flag list with a one-line definition of each, in English, with two or three Egyptian Arabic phrasings for the hard ones (for example مش بيرد, مبيردش, ما بيردش for not responding).
3. The three-value rule: use `unknown` unless the caller said it. Never guess that someone is breathing, awake or unhurt.
4. The evidence rule: copy the caller's exact words; do not translate or tidy them.
5. The instruction to return JSON matching the schema.

**Examples**

- Include 8 to 12 worked examples, each a report and its filled flags.
- Cover every service, both languages, at least two denials, one vague report and one non-emergency.
- During evaluation, take examples only from the training folds, never from the fold being tested.

**Things to test early**

- Does the model mark `unknown` reliably, or does it fill gaps with `no`? This is the most likely failure.
- Does the English and the Arabic version of the same report give the same flags?
- Does a shorter flag list per call work better? If one call with all flags is unreliable, split into three calls (medical, fire, police) and measure the extra time.

Keep the prompt in a versioned file and write its version into every output record.

## 10. Evaluation

Measure each service separately, and treat ranking an urgent case too low as the worst error. Overall accuracy is reported but is not the goal.

**What counts as truth**

- Use a row only if its `Reviewer decision` is filled. For "Change" rows, use the reviewer's corrected labels.
- Until the review is done, results on the draft labels are provisional and must be labelled so in every report.
- Flag-level truth does not exist yet. Hand-annotate flags for about 40 rows, chosen across services and levels, and have the owner check them.

**Splits**

- Group by incident: strip the `-B` suffix so an update stays with its original, and keep the English and Arabic versions of a row together.
- Five grouped, stratified folds with seed 42, as in the old notebook, so results are comparable.
- The model is not trained, so folds matter only for choosing prompt examples and for the baseline.
- Hold out the new invented scenarios as a separate test set. Never mix them into headline numbers for the real-source rows.

**Metrics, per service**

| Metric | Definition |
| --- | --- |
| Under-triage | True level HIGH or CRITICAL, predicted MEDIUM or lower |
| Critical miss | True level CRITICAL, predicted below HIGH |
| Over-triage | True level MEDIUM or lower, predicted HIGH or CRITICAL |
| Missed service | True level above NONE, predicted NONE |
| Exact match | Predicted level equals true level |
| Weighted agreement | Quadratic weighted kappa on the five ordered levels |

**Metrics for the system**

- Flag accuracy on the hand-annotated rows, with `unknown` errors counted separately.
- Share of quotes that fail the evidence check.
- Share of replies that fail schema validation.
- Time per report: median and 95th percentile.
- Share of rows where the English and Arabic versions give a different level.

**Baseline.** Retrain the notebook's TF-IDF + logistic regression on the new labels, one classifier per service, on the same folds. The new module must beat it on under-triage for every service.

**Proposed pass marks** (to confirm with the owner and the reviewer)

- Zero critical misses on reviewed rows.
- Under-triage clearly below the baseline for each service.
- No more than 2% of replies failing validation.

Report results by source batch as well. The road batch is almost all urgent, so its numbers alone say little.

## 11. Milestones and repo layout

Build in this order. Each milestone has a check that must pass before the next starts.

| # | Milestone | Done when |
| --- | --- | --- |
| M0 | Environment: Python project, Ollama installed, one candidate model pulled | A test prompt returns in Arabic and `ollama ps` shows the model fully on GPU |
| M1 | Data loader for the relabel workbook | Loads 110 rows and 24 new scenarios with service labels, incident groups and review status; original sheets unchanged |
| M2 | Flag schema and extractor | Every row returns a schema-valid reply in both languages |
| M3 | Evidence validator | A deliberately invented quote is caught and its flag reset to `unknown` |
| M4 | Rules engine reading `rules.yaml` | Unit tests cover every rule and every override; hand-written flags for 10 rows give the expected levels |
| M5 | Output record, dispatcher card and a command-line entry point | `triage "<report text>"` prints the card and writes the JSON record |
| M6 | Evaluation harness and retrained baseline | One command produces the metrics tables of section 10 for the baseline and the module |
| M7 | Model comparison | A short report ranks the candidate models on under-triage, validation failures and speed, and names the choice |
| M8 | Fallback path | With Ollama stopped, the module still returns a record marked for human review |
| M9 | Multi-turn updates | The `-B` rows, run as a second turn after their originals, produce an updated record |

**Suggested layout**

```
najda-triage/
  data/                 relabel workbook (read-only)
  config/
    rules.yaml          scoring rules and thresholds
    recommendations.yaml text per service and level
    prompt_v1.md        system prompt and examples
  src/najda/
    schema.py           Pydantic flag and record models
    extract.py          Ollama call, retry, parsing
    validate.py         schema and evidence checks
    rules.py            rules engine
    card.py             record and dispatcher card
    fallback.py         keyword rules and baseline classifier
    cli.py
  eval/
    load_data.py
    baseline.py
    run_eval.py
    reports/
  tests/
  logs/
  CHANGELOG.md
```

Deliver working code with tests, the evaluation report, and a one-page note on what was measured and what was not.

## 12. Guardrails and open questions

**Rules the agent must not break**

- Never make the module dispatch or assign anything. It recommends only.
- Never send report text, transcripts or labels to a cloud service.
- Never let the language model output an urgency level directly.
- Never treat `unknown` as `no`.
- Never lower a level because a report seems unreliable. Flag it for human review instead.
- Never edit the original `Review` sheet or overwrite the workbook. Write results to new files.
- Never present results on unreviewed draft labels as validated. Say "provisional" in the report.
- Never describe the module as safe for live emergency use. It is a research prototype until tested on real calls with qualified oversight.

**Known limits to state in every report**

- The data is small (110 rows), partly translated from French and American sources, and contains no real Egyptian calls.
- The rubric and labels are drafts written without professional review.
- The police and multi-service scenarios are invented.

**Open questions for the owner**

- [ ] Who reviews the rubric and the labels? Ideally one person each from ambulance, fire and police.
- [ ] At which ambulance level should the card say "send": HIGH, or only CRITICAL?
- [ ] How much system RAM does the laptop have, and which operating system?
- [ ] Will the final system run on this laptop or on a server? The model choice depends on it.
- [ ] Is commercial use planned? It limits which models are allowed.
- [ ] Can real, anonymised call transcripts be obtained, even 50?
- [ ] Is sending call audio to an external speech service acceptable, given the local-only rule?
- [ ] Will dispatchers' final decisions be logged? They are the best future training data.

## Sources

- [Ollama: structured outputs](https://registry.ollama.ai/blog/structured-outputs) (schema passed in the `format` parameter; temperature 0 advised)
- Baseline figures: the project notebook `npl-egybert.ipynb`
- Label counts: `NAJDA-Pilot2-three-service-relabel.xlsx`, sheet `Relabel summary`
