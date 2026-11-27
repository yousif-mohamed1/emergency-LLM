# M4 policy sources and decisions

Current prompt **v11**, rules **v1.8-attack-victims**, 72 flags, 37 rules (draft). Attacker names are captured; a crowd at risk in an attack gets ambulance HIGH; a wound verb during a detected attack marks a stab. Known misses: glass-cut accident read as an attack; HARM-09 Arabic intermittent. New `fracture`/`head_injury` flags; gas leak in a building scores fire HIGH; live: police 20/20, digit 14/14. Police-only gaps fixed (`AMB-17`; choking, seizure and loss of consciousness now score ambulance HIGH) and owner-selected Egyptian-context rules added (`AMB-18`, `AMB-19`, `FIRE-08`, `FIRE-09`, `POL-07`, `POL-08`). Most former review-only flags now carry a draft level. A reported injury sign now implies `patient_present: yes` unless the caller denied it (`PATIENT_SIGNS` in `src/najda/rules.py`). **74 unit tests pass; no live extraction rerun.** See the November 24 entries in `CHANGELOG.md`; the sections below are historical.

## November 19 industrial extension

Current prompt **v9**, rules **v1.3-industrial**, 68 flags and 28 scoring rules. Owner-selected draft HIGH routing adds ambulance/fire rescue for machinery entrapment, ambulance for chemical exposure with a reported patient, and fire/rescue for chemical spills, confined-space danger and electrical hazards. The police intentional-harm patch is preserved. **68 unit tests pass; 15/16 targeted bilingual extraction checks pass.** Arabic empty-tank inspection still falsely triggers confined-space danger. Workbook unchanged; 6/6 short-check replies schema-valid. See `docs/industrial-rules-2026-11-19.md`. Earlier metrics below are historical.

## November 19 owner correction: intentional harm routes to police

`POL-01` now also matches arson_attempt, weapon_assault and the new threat_to_harm flag at CRITICAL. A non-emergency claim cannot override supported intentional harm. This supersedes the earlier review-only treatment of those two new incident flags. Prompt v8, 63 passing unit tests, and 19/20 targeted bilingual local checks; one Arabic hypothetical false positive remains. See `docs/police-harm-fix-2026-11-19.md` (from the project root) for scope and evidence.


## November 18 extension: new facts, review-only alerts

The owner requested 100 fresh bilingual scenarios and new flags, specifically including deliberate attempts to burn a house and weapon attacks. The owner selected **review alerts while retaining existing urgency rules**. Twelve binary flags were added: `allergy_reported`, `animal_bite`, `heat_exposure`, `pregnancy_bleeding`, `diabetes_related_problem`, `water_flooding`, `chemical_spill`, `lift_entrapment`, `stalking_or_harassment`, `suspicious_package`, `arson_attempt`, and `weapon_assault`.

Their configured `review_alerts` explain the uncovered category and supply a question in English/Egyptian Arabic. They fire only on a supported yes. They do not independently assign a level, infer an injury, or turn unknown into no. Existing symptom/scene flags still trigger the original 25 rules; the ambulance sending threshold remains HIGH. This is version `v1.1-review-alerts`. The historical plan said to add a flag only when a rule needs it; this owner-approved extension uses the flags in explicit review rules rather than inventing urgency levels.

An attempted arson without confirmed flames therefore requires review even if no fire scoring rule matches. A weapon attack needs its independently supported weapon/violence facts for existing police rules. Conversely, the retained broad `weapon_present` rule also scores a reported carried weapon when an attack is denied. Neither this evaluation nor the new flags establishes professional approval of that policy. The synthetic batch has no independently reviewed service-level gold labels.

See [evaluation scope](../eval/README.md). These extensions represent new extraction distinctions, not proof that every underlying incident type was absent from the old workbook.

Source: the November 16 handoff plan, especially sections 6 and 11, and `Final V_1.xlsx / Rubric (draft)` read without modification. The plan is copied to `build-plan.md`. The owner's current instructions supersede its historical status: 110 proposals are accepted, 24 invented rows remain unreviewed, Qwen3 4B is selected locally, and the ambulance sending threshold is HIGH (confirmed November 17). Rubric approval by qualified service reviewers has not been established; rule status stays draft.

## Configuration semantics

Each rule has an ID, service, level and one or more alternative clauses. Each clause requires all its known facts. Binary equality is literal: `unknown` does not match `no`. Categorical values such as `infant` and `building` remain supported, with evidence. Every matched rule ID is retained; the highest level wins per service and overall. Config is reloaded for each CLI invocation. No model is asked to choose levels.

The plan contains two explicit uncertainty examples despite also saying rules only fire on known facts. These are represented as separate `unknown` gates, always alongside a known incident fact and a human-review reason:

- **AMB-09:** A reported crash/pedestrian impact and no patient-state information. All 11 patient-state flags plus `patient_present` must be unknown. Explicitly reported wellness or any stated patient condition prevents this particular uncertainty rule from firing. Other rules still apply. This implements the plan's broad crash rule; the rubric's distinction between high- and low-speed unknown-condition crashes cannot be fully represented by the existing schema.
- **FIRE-02:** Building flames/smoke with `everyone_out: no`, or evacuation unknown. There is no separate occupied-building flag, so unknown occupancy is handled conservatively as CRITICAL with review, not asserted as a fact. `everyone_out: yes` removes this escalation; other danger rules may still give CRITICAL. This interpretation needs policy review before operational use.

No generic inequality operator converts unknown into no. Malformed configurations fail before inference. YAML uses a SafeLoader subclass and rejects duplicate mapping keys; quoted `"yes"`/`"no"` avoid YAML boolean conversion.

## Plan/rubric differences

The rule table implements the plan's starter rules. Where its specific examples and the older rubric disagree, this prototype follows the starter table and records the issue:

- All reported chest pain is HIGH in the starter table. There is no duration flag to express the rubric's ten-minute criterion.
- People inside/trapped with flames are ambulance CRITICAL in the starter table; rubric general rule 4 says at least HIGH. Smoke with people inside is HIGH; a person inside not answering with smoke/flames is CRITICAL.
- Flames alone establish at least fire HIGH; reported crash/fire, tunnel fire/smoke, building evacuation uncertainty and entrapment can raise it. This avoids an uncovered active-fire case simply because evacuation was omitted. A standalone gas/fuel leak establishes at least MEDIUM; this does not assert an absence of fire.
- The build plan's standalone structure-collapse rule is fire CRITICAL even without confirmed entrapment.
- The existing `people_inside_or_trapped` and `high_speed_or_highway` fields combine concepts. The infant rule follows the plan's entire cause group, including the latter field; the grouping is coarse and needs review.
- Police road injury requires explicit patient/injury observations alongside a crash. Vehicle/outdoor location alone does not prove a road scene. Police fire-cordon MEDIUM requires flames plus a building or explicit road/tunnel context.
- The rubric's electric shock with loss of consciousness, building smoke, and injury-free crash blocking a road are representable and included as additional rules.

Cross-service behavior follows the plan: missing location/detail never lowers levels; questions put those gaps first. Violence/weapon/threat rules add an ambulance scene-safety note without inferring a patient. Explicit non-emergency statements override all levels to NONE with `OVR-NON-EMERGENCY`; if other rules had matched, a conflict review reason is also emitted. This override is a prototype policy requirement, not a claim that an emergency can be excluded safely.

## Known gaps

The current flag schema cannot distinguish minor versus larger burns, mild versus severe nonspecific illness, fever/cough, past theft/noise, found versus missing child, low-speed impact, regular contractions, head/spinal injury, vomiting blood, suspicious package or brake smoke. No new flags were added without a corresponding extraction design. LOW recommendation texts exist but there are no LOW scoring rules yet. (Superseded November 24: choking, seizure and electric shock now have draft standalone levels; suspicious package is now scored.) Uncovered cases can return NONE, with review; NONE is not proof that no service is needed.

Two of the ten hand-authored rule fixtures intentionally expose accepted-label differences:

| Row | Config result | Accepted workbook label | Reason |
| --- | --- | --- | --- |
| SIM-002 | Police NONE | HIGH | Scooter crash contains no explicit injury or other police trigger |
| SIM-003 | Ambulance MEDIUM | LOW | Burn flag has no minor-burn category |

These fixtures test the stated rules, not model extraction accuracy or professional label validity. Do not tune to these ten rows and call them an independent test set. M6 should separately report reviewed-row service metrics and provisional invented-scenario results, using incident/language grouping from the plan.

## Implementation references

Verified runtime: Python 3.14, Pydantic 2.14.3, openpyxl 3.1.5, PyYAML 6.0.3. Config cross-field checks use [Pydantic model after validators](https://docs.pydantic.dev/latest/concepts/validators/#model-validators). YAML parsing follows [PyYAML SafeLoader documentation](https://pyyaml.org/wiki/PyYAMLDocumentation#loading-yaml). These references concern software behavior; the project plan/rubric is the source of the provisional scoring policy.
