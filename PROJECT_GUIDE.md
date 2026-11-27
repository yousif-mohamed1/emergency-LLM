# NAJDA: complete project guide

Written on **24 November 2026**, from the source code and saved project records in this folder. This explains the implemented system, its development history, experiments, and remaining work. Historical test results below are saved results, not tests rerun for this document. Links are relative so they continue working when you move the project.

## 1. What the project does

NAJDA accepts an emergency report written in English or Egyptian Arabic and produces separate advisory results for **ambulance**, **fire/rescue**, and **police**. Each result includes an urgency level, recommendation text, matched rule IDs, and evidence quotes. It also suggests follow-up questions and reasons for human review.

The main design decision is to separate language understanding from policy:

- **Qwen reads the report and extracts facts.**
- **Python verifies the structure and quotes.**
- **Configured rules assign service levels.**
- **A human reviews the recommendation and decides what to do.**

This repository implements service urgency levels (`NONE`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`). It does not produce an ESI 1–5 hospital triage score. It does not actually dispatch vehicles or assign units. Its policies remain marked `draft`.

## 2. Where to find the main parts

They are split across these files:

- **Flag definitions:** [src/najda/schema.py](src/najda/schema.py). Defines what facts the system can represent and their allowed values.
- **Python rule engine:** [src/najda/rules.py](src/najda/rules.py). Evaluates validated flags, selects levels, and constructs the advisory result.
- **Actual rule conditions and severity levels:** [config/rules.yaml](config/rules.yaml). Contains rules such as `AMB-16`, their conditions, review alerts, and the ambulance recommendation threshold.
- **Recommendation wording:** [config/recommendations.yaml](config/recommendations.yaml). Maps each service and level to the text displayed to the user.
- **Qwen instructions:** [src/najda/prompt_v10.md](src/najda/prompt_v10.md). Explains how to interpret reports, quote evidence, and distinguish related incidents.
- **Model extraction and validation:** [src/najda/extract.py](src/najda/extract.py). Builds the prompt, calls Ollama, parses facts, retries invalid output, and checks evidence.
- **Ollama connection and default model:** [src/najda/smoke.py](src/najda/smoke.py). Defines `qwen3:4b-q4_K_M`, provides the local HTTP helper, and checks Arabic inference/GPU loading.

The current source selects prompt **v10**, **8192 context tokens**, and rules **v1.4-digit-injury**. The appendices below list every current flag, rule condition, review alert, and recommendation.

## 3. What Qwen actually does

Qwen is the language model used to turn free-form language into structured observations. For example, a caller may describe a symptom in Egyptian dialect, use a typo, mention several incidents, or explicitly deny a fact. Qwen attempts to map that wording to the definitions supplied by the application.

For each request, `system_prompt()` combines the active prompt file with **all flag names and definitions from `schema.py`**. The caller's report is sent separately as the user message. Ollama also receives a JSON schema that constrains the response format.

Qwen is asked to output a JSON array like this:

```json
[
  {
    "evidence": "My finger was cut off",
    "flag": "digit_amputation",
    "value": "yes",
    "said_by_caller": true
  }
]
```

This is an illustrative observation, not a recorded model run. The evidence must occur exactly in the original report. Qwen may return additional observations when the report supports them.

Qwen does **not** choose the final ambulance/fire/police levels, write the recommendation text, decide the sending threshold, or execute dispatch. The prompt explicitly forbids urgency and recommendations. Its extraction can still indirectly change the result: if it misses or invents a fact, the rules receive the wrong input.

### Qwen versus Ollama versus Python

| Component | Responsibility |
| --- | --- |
| Qwen | Interprets the report and generates observations. |
| Ollama | Loads and runs the model locally and exposes the HTTP API. |
| Python extractor | Sends requests, validates responses, checks quotes, and manages one retry. |
| Python rule engine | Applies explicit service rules to the validated observations. |
| Browser interface | Accepts reports and displays/export results. |

The application calls Ollama at `127.0.0.1:11434`. This runtime inference path stays on the local computer. Installing packages, downloading weights, and the separate cloud training workflow are different activities.

### Current inference settings

In [extract.py](src/najda/extract.py): `num_ctx=8192`, `num_predict=1024`, `temperature=0`, `seed=42`, `stream=false`, and `keep_alive="5m"`. Qwen requests set `think=false`. These settings aim for constrained, repeatable extraction; they do not prove semantic correctness or identical outputs across runtime versions.

The normal UI uses the base Qwen model. A Gemma comparison candidate is supported by the extraction CLI. The current extractor accepts only the two named candidates; using a custom fine-tuned model in the app requires updating that selection as well as checking compatibility.

## 4. The complete request flow

```mermaid
flowchart TD
    A[Caller report in browser] --> B[web.py validates request]
    B --> C[extract.py builds prompt and output schema]
    D[schema.py flag definitions] --> C
    E[prompt_v10.md instructions] --> C
    C --> F[Ollama runs Qwen locally]
    F --> G[JSON observations]
    G --> H[Parse and validate facts and exact quotes]
    H --> I[rules.py scores validated flags]
    J[config/rules.yaml] --> I
    K[config/recommendations.yaml] --> I
    I --> L[Service levels, evidence, questions and review notes]
    L --> M[Browser display and optional JSON download]
```

1. The user enters a report and selects English or Egyptian Arabic.
2. The browser sends `POST /api/analyze` with the report and language.
3. The server checks the request and allows one inference request at a time.
4. The extractor sends the report, instructions, definitions, and output schema to Qwen through Ollama.
5. The response is parsed into observations. Missing flags default to unknown.
6. Invalid format, conflicting duplicate values, or non-verbatim quotes can trigger one retry with corrective feedback.
7. On the second attempt, certain unsupported observations can be cleared to unknown. If cleanup removes every asserted fact, extraction fails. An intentionally empty valid array is a different case and can proceed to review with no matched rules.
8. The rule engine checks quotes again and evaluates all relevant rules.
9. The server adds incident metadata and returns the result. The browser displays it and allows a manual JSON download.

Connection errors, timeouts, invalid output, and invalid configuration produce errors rather than a fabricated all-clear recommendation.

## 5. Flags and evidence

A flag is one named fact, such as `breathing_difficulty`, `weapon_present`, or `digit_amputation`.

Most flags accept:

| Value | Meaning |
| --- | --- |
| `yes` | The report supports the fact. |
| `no` | The report explicitly denies that fact. |
| `unknown` | The report does not establish either answer. |

The categorical exceptions are `age_group` (infant/child/adult/elderly), `victim_count` (one/several/many), and `location_type` (building/vehicle/outdoors). Each also permits unknown.

Every internal observation contains `value`, `evidence`, and `said_by_caller`. Known facts require a nonempty quote and `said_by_caller=true`. This field is a required assertion about the source, not an independently measured confidence score. Internal unknown observations have empty evidence and `said_by_caller=false`.

The wire format from Qwen can include an unknown observation with a quote describing uncertainty. `parse_flags()` drops these unknown entries when constructing the internal object; omitted flags receive the default unknown value. There is no automatic UI log of these discarded uncertainty quotes.

`verify_evidence()` checks an exact consecutive substring: it does not normalize case, spaces, spelling, or Arabic characters. This detects invented or altered quotes. **It does not establish that Qwen understood the quote correctly.** A heart-condition statement incorrectly interpreted as chest pain can pass quote matching if the quoted text exists.

Agreeing duplicate observations are collapsed. Conflicting values for the same flag cause a validation error and retry. Pydantic rejects unsupported fields and invalid values.

## 6. How the rules work

In `rules.yaml`, each rule has an ID, service, level, description, and `when` alternatives. Within one alternative, every condition in `all` must match (**AND**). Different alternatives are **OR**.

```yaml
- id: AMB-16
  service: ambulance
  level: HIGH
  description: Reported partial or complete digit amputation.
  when:
    - all: {digit_amputation: "yes"}
```

This simplified excerpt means: when a supported digit amputation is reported, the configured draft policy assigns ambulance HIGH. It does not independently assign fire/rescue or police.

All matching rules are collected, and the highest matching level wins separately for each service. A later HIGH match cannot lower an earlier CRITICAL match. The overall level is the highest of the three service levels. `LOW` exists in the level vocabulary and recommendation table, but no current scoring rule assigns LOW.

Some rules explicitly test unknown information alongside known facts. For example, a reported road crash with all listed patient-state facts unknown can trigger `AMB-09`. That is a deliberate uncertainty policy; unknown never means no.

Other important behavior in [rules.py](src/najda/rules.py):

- **Ambulance threshold:** currently HIGH, so HIGH and CRITICAL recommend sending. The threshold changes the sending recommendation, not the computed urgency level.
- **No matched rule:** produces NONE with review guidance. NONE is not proof that the service is unnecessary.
- **Missing location or usable details:** adds questions and review reasons without reducing urgency.
- **Review alerts:** a configured flag with value yes adds a review reason and a question. An alert is separate from a scoring rule; a flag can participate in both.
- **Question limit:** at most two unique questions; location/detail questions take priority.
- **Non-emergency override:** an explicit `not_an_emergency=yes` normally overrides all services to NONE. Supported intentional-harm flags prevent this override and add a conflict review reason. Without intentional-harm flags, the override still applies even when other rules matched; this is the current draft behavior, not a recommendation to adopt it as policy.
- **Scene safety:** certain CRITICAL police results add a note that ambulance should wait nearby until the scene is safe.
- **Draft status:** the current configuration adds a human-review reason to every successful result.
- **Configuration validation:** rejects duplicate YAML keys, duplicate rule IDs, unknown flags, invalid values, and incomplete recommendation tables.

### Example: accidental finger amputation

For a report such as “My finger was cut off by a saw,” the intended extraction includes `digit_amputation=yes` with an exact quote. Assuming there are no additional supported danger facts, `AMB-16` yields ambulance HIGH, with fire and police NONE. It also adds a review question about the extent, bleeding, and entrapment.

If the report separately states severe bleeding, `AMB-04` can raise ambulance to CRITICAL. If a person is still caught in the machine, `AMB-14` and `FIRE-07` can also match. These are rule illustrations, not new live inference results.

## 7. Application, interface, and setup files

| File | What it does |
| --- | --- |
| [launch.py](launch.py) | Adds this project's `src` directory to the Python path and launches the web server with this project's config directory. |
| [Start-NAJDA.cmd](Start-NAJDA.cmd) | Windows double-click launcher; uses `.venv` if present, otherwise the Python launcher, and opens the browser. |
| [Setup-NAJDA.cmd](Setup-NAJDA.cmd) | Creates `.venv`, installs the project, and prints Ollama/model setup instructions. |
| [pyproject.toml](pyproject.toml) | Defines package metadata, Python requirement, dependencies, and bundled prompts/UI assets. |
| [src/najda/web.py](src/najda/web.py) | Local HTTP server, status endpoint, analysis endpoint, request validation, error responses, and incident metadata. |
| [src/najda/ui/index.html](src/najda/ui/index.html) | Browser page structure: report input and result sections. |
| [src/najda/ui/app.js](src/najda/ui/app.js) | Requests analysis, renders service cards/quotes/flags, handles errors and stale results, and downloads JSON. |
| [src/najda/ui/app.css](src/najda/ui/app.css) | Page layout, colors, typography, and visual states. |

The main Python dependencies are `openpyxl` for Excel, `pydantic` for structured validation, and `PyYAML` for configuration. The server uses Python's standard-library HTTP server rather than a web framework.

The default interface is `http://127.0.0.1:8765`. It accepts reports up to 4,000 characters. The server binds only to loopback, checks Host/Origin and a session token, restricts served assets, and suppresses access logs. This is a local development interface.

The status badge checks that Ollama responds and the configured model is installed. It does not prove that a report will extract successfully. The interface displays explicit extraction, timeout, model-request, and validation errors.

Reports are not automatically persisted by the UI. JSON download is an explicit user action. Evaluation runners do write their own reports and traces, so the absence of UI logging does not mean every workflow is non-persistent.

### What the output fields mean

| Field | Meaning |
| --- | --- |
| `services` | Ambulance/fire/police levels, recommendations, fired rules, and supporting evidence. |
| `overall_level` | Maximum of the service levels. |
| `flags` | Supported known observations, including explicit denials. Unknown defaults are omitted from the scoring result. |
| `ambulance_send_recommended` | Whether ambulance meets the configured sending threshold. |
| `questions_to_ask` | Up to two configured follow-up questions. |
| `needs_human_review`, `review_reasons` | Whether and why the result needs review. |
| `cleared_flags` | Observations removed during cleanup/evidence verification. |
| `notes`, `advisory_only` | Interpretation notes and the explicit advisory marker. |
| `rules_version`, `rules_status` | Policy identity and approval state. |
| `incident_id`, `timestamp`, `report`, `language` | Web-response metadata and original report. |
| `source`, `turn` | Currently text and turn 1; these do not imply implemented multi-turn conversation. |
| `model`, `latency_ms` | Model/prompt/rules metadata and elapsed analysis time. `fallback_used` is currently false. |

## 8. Workbook and evaluation data

[Final V_1.xlsx](Final%20V_1.xlsx) is the source workbook. The project records describe 110 accepted proposals and 24 unreviewed invented scenarios, with English and Egyptian Arabic versions: 134 scenarios / 268 texts. Accepted labels are not equivalent to independently validated clinical policy.

[src/najda/load_data.py](src/najda/load_data.py) reads the workbook, parses bilingual scenarios and reviewed labels, handles reviewer corrections, and defines the shared `Level` enumeration. The workbook is an input/reference asset; normal UI requests do not retrieve workbook examples or modify it.

[src/najda/evaluate.py](src/najda/evaluate.py) runs frozen synthetic cases through extraction and scoring, compares annotated facts, summarizes results, and audits duplicate/near-duplicate report text.

| Path | Purpose |
| --- | --- |
| [eval/README.md](eval/README.md) | Evaluation commands and annotation limitations. Some descriptions reflect older rule versions. |
| [eval/datasets](eval/datasets) | Frozen bilingual cases and spreadsheet-readable versions. |
| [eval/reports](eval/reports) | Saved model responses, measurements, summaries, and targeted regression results. |
| [eval/seen-reports.jsonl](eval/seen-reports.jsonl) | Registry used to detect report reuse when constructing later datasets. |
| [tests/fixtures](tests/fixtures) | Fixed inputs and expected behavior for automated tests. |

The fresh evaluation batch contains 100 scenarios / 200 texts, split by scenario into 70 development and 30 held-out scenarios. Its annotations are partial and provisional. Lexical novelty screening cannot establish absence from model pretraining or detect every semantic paraphrase.

Three different measurements must stay separate: **schema validity** (the output has the right shape), **fact extraction correctness** (the selected facts match annotations), and **service routing correctness** (the configured levels match expectations). None alone proves clinical accuracy.

## 9. Work completed and recorded results

| Stage | What was implemented or investigated | Evidence / limitations |
| --- | --- | --- |
| Local model setup | Qwen/Ollama integration, Egyptian Arabic smoke check, GPU-loading check, and Gemma comparison option. | [smoke.py](src/najda/smoke.py); historical GPU checks do not establish current runtime state. |
| Workbook ingestion | Read-only bilingual scenario loading and reviewed-label parsing. | [verification notes](docs/verification-2026-11-17.md). |
| Initial extraction | Structured flags, exact evidence, unknown defaults, validation and cleanup. | [extract.py](src/najda/extract.py), [schema.py](src/najda/schema.py). |
| Deterministic advisory scoring | Configurable ambulance/fire/police rules, recommendation threshold, questions, evidence, and review reasons. | [policy decisions](docs/rules-decisions.md). |
| Browser interface and transfer | Local input/results page, JSON export, setup and portable launchers. | [TRANSFER.md](TRANSFER.md); Python, Ollama and weights remain separate installations. |
| Fresh bilingual evaluation | 100 scenarios / 200 texts, prompt development, saved held-out results, and report novelty registry. | [evaluation report](docs/evaluation-2026-11-18.md). |
| Police correction | Intentional harm, attempted arson, weapon assault and harm threats route directly to police; intentional harm prevents non-emergency suppression. | [police correction](docs/police-harm-fix-2026-11-19.md): 19/20 targeted checks matched; an Arabic hypothetical false alert remained. |
| Industrial extension | Added machinery entrapment, chemical exposure/spill, confined-space danger and electrical hazard handling. | [industrial notes](docs/industrial-rules-2026-11-19.md): 15/16 targeted extraction checks matched; empty-tank Arabic false alert remained. |
| Digit-injury correction | Distinguished cuts from amputations, ongoing entrapment, violence and bleeding severity; added `AMB-16` and prompt v10. | [digit-injury notes](docs/digit-injury-fix-2026-11-19.md): 14/14 targeted service checks and 99/100 annotated flag checks matched. |
| UI failure diagnostics | Clearer status/error messages and shorter retry guidance after a failed Arabic report. | [CHANGELOG.md](CHANGELOG.md): 72 unit tests reported passing; a heart-condition/chest-pain interpretation error remained. |
| Project graph | Generated navigation graph, report, workbook conversion and extraction audit. | [graph report](graphify-out/GRAPH_REPORT.md); incomplete coverage and integrity warnings remain. |
| Fine-tuning preparation/trials | Separate data builder, baseline evaluator, QLoRA trainer, local timing trials and cloud notebook. | Details in the next section. No completed fine-tuned deployment established by the inspected local artifacts. |

The v6 frozen evaluation recorded 375/434 selected development checks and 162/190 held-out verification checks correct, 198/200 successful extractions, and 125/200 texts matching every annotated check. These belong to v6; they are not v10 accuracy figures. The early 268/268 workbook schema-valid result likewise measured format compliance after cleanup, not correct interpretation.

Older documents contain historical settings and checkpoints. For example, earlier 4096-context and prompt-v9 references do not override the current `extract.py` selection. The current code/configuration is the source for implemented behavior; dated reports explain what was tested at that time.

## 10. Fine-tuning: what exists and what is active

The [fine-tuned](fine-tuned) directory is a separate experimental workflow intended to teach the model to follow supplied flag definitions, preserve quotes, and avoid inventing negative facts. Fine-tuning changes model parameters; prompt editing changes instructions supplied at inference. Adding a definition to `schema.py` does not train the model.

| File or folder | What it does |
| --- | --- |
| [docs/fine-tuning-plan.md](docs/fine-tuning-plan.md) | Experimental design and success criteria. |
| [fine-tuned/README.md](fine-tuned/README.md) | Workflow and export instructions; its seed-only status paragraph is older than the expanded data build. |
| [fine-tuned/source](fine-tuned/source) | Seed and generated bilingual scenarios with provisional fact labels and exact quotes. |
| [fine-tuned/holdout.json](fine-tuned/holdout.json) | Ten flags excluded from training prompts to test transfer to unseen flag definitions. |
| [fine-tuned/changed_definitions.json](fine-tuned/changed_definitions.json) | Tests whether the model follows changed definitions rather than memorized flag names. |
| [fine-tuned/finetune.py](fine-tuned/finetune.py) | Validates sources, checks novelty, creates training/evaluation splits, and evaluates Ollama models. |
| [fine-tuned/data](fine-tuned/data) | Built training, validation, held-out-flag, and changed-definition datasets. |
| [fine-tuned/train.py](fine-tuned/train.py) | Token-length checks, QLoRA training, checkpoint resume, and adapter merge. |
| [fine-tuned/requirements.txt](fine-tuned/requirements.txt) | Separate training dependencies. |
| [fine-tuned/test_finetune.py](fine-tuned/test_finetune.py) | Tests split isolation, held-out flags, exact quotes, prompt consistency, and scoring behavior. |
| [fine-tuned/reports](fine-tuned/reports) | Seed and expanded base-model benchmark records. |
| [fine-tuned/out](fine-tuned/out) | Local trial measurements, training logs, checkpoints, and saved adapter artifacts. |
| [fine-tuned/cloud/najda_finetune_colab.ipynb](fine-tuned/cloud/najda_finetune_colab.ipynb) | Cloud workflow prepared for training and model export. |
| [fine-tuned/cloud/najda-ft-upload.zip](fine-tuned/cloud/najda-ft-upload.zip) | Prepared cloud-upload bundle; a snapshot that may need rebuilding after source changes. |
| [fine-tuned/codex](fine-tuned/codex) | Task handoffs for training and export/comparison. |

The saved [build summary](fine-tuned/data/build_summary.json) records **314 source scenarios**, **1,896 training examples**, **48 validation examples**, **106 held-out-flag cases**, and **16 changed-definition cases**. Training prompts vary flag subsets and order; some rename flags so their definitions must carry the meaning. Splits separate situation templates.

The expanded [base-model summary](fine-tuned/reports/base-full-2026-11-20.summary.json) records:

| Set | Correct checks | Target facts correct |
| --- | --- | --- |
| Validation | 634/768 | 185/290 |
| Held-out flags | 1,232/1,520 | 93/116 |
| Changed definitions | 6/16 | 6/16 |

Overall, 15/170 texts matched all checks, with one error and 31 non-verbatim quotes recorded. This evaluator uses one raw attempt without the app's retry/cleanup, so it is not directly comparable to complete-app evaluation.

QLoRA trains smaller adapter parameters around a quantized base model. `train.py` uses answer-focused training, gradient checkpointing, evaluation/checkpoints, and an adapter merge command. Export is intended to merge the adapter, convert to GGUF, quantize, import into Ollama, then compare the result before changing the app.

The local [timing record](fine-tuned/out/job1-trial-results.json) says full training was not launched after slow trials. The saved [training log](fine-tuned/out/train_log.json) records a four-step run at roughly 0.00225 epoch; adapter files therefore do not prove full training completion. The README describes moving training to the cloud. A completed cloud run, final exported model, and successful fine-tuned-vs-base comparison were not established by this local inspection. **The application source still selects the base Qwen model.**

## 11. Tests and project navigation artifacts

| Test file | Main responsibility |
| --- | --- |
| [tests/test_load_data.py](tests/test_load_data.py) | Workbook parsing and label handling. |
| [tests/test_smoke.py](tests/test_smoke.py) | Local model request/smoke behavior. |
| [tests/test_extract.py](tests/test_extract.py) | Extraction format, prompt and response handling. |
| [tests/test_evidence.py](tests/test_evidence.py) | Exact quotes, cleanup, duplicates, uncertainty and retry behavior. |
| [tests/test_rules.py](tests/test_rules.py) | Rule alternatives, precedence, configuration and overrides. |
| [tests/test_evaluate.py](tests/test_evaluate.py) | Evaluation and review-alert behavior. |
| [tests/test_web.py](tests/test_web.py) | HTTP interface, validation and error behavior. |
| [tests/test_industrial.py](tests/test_industrial.py) | Industrial-hazard routing and retained higher-priority rules. |
| [tests/test_digit_injury.py](tests/test_digit_injury.py) | Digit-amputation routing and related distinctions. |

Unit tests check programmed behavior on controlled inputs. They cannot establish that Qwen interprets arbitrary real reports correctly. Live model evaluation is a separate check.

The [graphify-out](graphify-out) directory maps project relationships for navigation. [build_project_graph.py](graphify-out/build_project_graph.py) assembles the graph, [graph.html](graphify-out/graph.html) displays it, and [graph.json](graphify-out/graph.json) stores the graph. The converted workbook Markdown, manifest, chunk lists, coverage files and extraction audit explain its source material.

The saved report describes 489 nodes and 925 edges after building; the raw health audit records 129 dangling endpoints and incomplete file-type coverage. These are different stages of the graph. It is not a guaranteed complete project inventory. The graph is not queried by the live extractor and is not a RAG knowledge source for Qwen.

Other supporting artifacts:

- [README.md](README.md): setup and usage overview.
- [PROJECT_STATUS.md](PROJECT_STATUS.md): historical checkpoints and remaining milestones.
- [CHANGELOG.md](CHANGELOG.md): changes and recorded verification.
- [docs/build-plan.md](docs/build-plan.md): original architecture and milestone plan, including unimplemented work.
- [NAJDA_COMPLETE_PDF_HANDOFF.md](NAJDA_COMPLETE_PDF_HANDOFF.md): earlier handoff document; interpret against current code.
- [TRANSFER.md](TRANSFER.md): moving the project to another computer.
- `najda-extraction-results*.txt`: historical extraction logs, not current source code.
- `.venv`, `__pycache__`, and `src/najda_triage.egg-info`: environment/cache/package metadata, not the flag definitions or policy.

## 12. How to run and change the project

From the project folder, after installing Python, dependencies, Ollama, and the model:

```powershell
# Open the local UI
py -3 -X utf8 launch.py --open

# Extract facts only
py -3 -X utf8 -m najda.extract --text "My finger was cut off by a saw."

# Extract facts and apply service rules
py -3 -X utf8 -m najda.rules --text "He is not responding when I speak to him."

# Check programmed behavior without running a full live benchmark
py -3 -X utf8 -m unittest discover -s tests -v
```

You can also double-click `Start-NAJDA.cmd`. If using the project's virtual environment directly, substitute `.venv\Scripts\python.exe` for `py -3`. Package-module commands require the editable installation described in README/setup.

| Desired change | Start here |
| --- | --- |
| Define a new fact or clarify its meaning | [schema.py](src/najda/schema.py). |
| Teach the prompt a language distinction or example | Active [prompt_v10.md](src/najda/prompt_v10.md); version deliberately when changing prompts. |
| Change which conditions yield HIGH/CRITICAL | [rules.yaml](config/rules.yaml). |
| Change recommendation wording | [recommendations.yaml](config/recommendations.yaml). |
| Change review questions | `review_alerts` in [rules.yaml](config/rules.yaml), or general `QUESTIONS` in [rules.py](src/najda/rules.py). |
| Change quote checks/retry/model parameters | [extract.py](src/najda/extract.py). |
| Change result logic or output fields | [rules.py](src/najda/rules.py) and [web.py](src/najda/web.py). |
| Change layout or displayed information | [UI files](src/najda/ui). |
| Train an experimental extractor | [fine-tuned workflow](fine-tuned/README.md). |

Adding a flag makes it available to extraction, but does not automatically add a service rule. Add a scoring rule or review alert if intended, then corresponding deterministic tests and bilingual extraction cases. Restart the running server after code/prompt changes so cached prompts and imported modules are refreshed.

## 13. Remaining work and limits

The core local extraction-to-advisory pipeline exists. The original full append-only logging/output-contract milestone is not complete simply because the UI exports JSON. Automatic persistent incident records, multi-turn state, a functioning fallback, full independently reviewed service evaluation, and production deployment remain unestablished in the inspected implementation.

Known recorded interpretation failures include unsupported denials, inferred bleeding severity, a hypothetical police alert, a routine tank inspection interpreted as danger, and heart history interpreted as chest pain. Targeted corrections improve selected cases but do not establish universal accuracy. The later prompt/policy changes have not been demonstrated here against a fresh complete benchmark.

The most important separation when discussing this project is: **extraction quality belongs to Qwen plus its prompt and validation; service policy belongs to the explicit rules; overall reliability depends on both.**

The following appendices are snapshots of the current source/configuration, included so every flag and rule can be inspected in one document. Future edits to those source files require updating these snapshots.

## Appendix A. Every flag and its meaning

There are **69 flags**. These are the definitions supplied to Qwen from [schema.py](src/najda/schema.py).

| Flag | Definition supplied to Qwen |
| --- | --- |
| `digit_amputation` | A finger, fingertip or toe is reported cut OFF, severed or partially amputated (صباعي اتقطع، الماكينة قطعتلي صباعي). جرح في صباعي / اتجرح صباعي means a wound ON a finger, NOT a severed finger: OMIT this flag unless loss of the digit is stated. A wound does not explicitly deny amputation either. Do not infer bleeding severity, entrapment, stabbing or violence. |
| `machinery_entrapment` | A person or body part is currently caught, pinned or being crushed by machinery or an industrial load (إيده محشورة في الماكينة، محشور تحت حمولة). Broken equipment alone, a past released injury, or an empty machine is insufficient. Do not assume bleeding or unconsciousness. |
| `chemical_exposure` | A person reportedly breathed industrial chemical fumes or had a chemical splash/contact on skin or eyes (استنشق أبخرة كيماويات، مادة كاوية دخلت في عينه). A nearby sealed container or spill without stated human contact is insufficient. Do not infer poisoning, burns or breathing difficulty. |
| `confined_space_incident` | A person is trapped, missing, unresponsive or in reported danger inside an industrial tank, silo, pit or similar confined space (محبوس جوه خزان، عامل مش بيرد جوه صومعة). Routine entry/work alone is insufficient. Do not infer gas, oxygen deficiency or collapse. |
| `electrical_hazard` | Caller reports an exposed live wire, arcing electrical equipment or an explicitly unsafe electrical installation (سلك كهربا مكشوف ولسه فيه تيار، شرر من لوحة الكهربا). Routine electrical work or an isolated faulty machine alone is insufficient. This does not establish a person received an electric shock or a fire. |
| `breathing_absent` | Caller thinks the person isn't breathing (مش بيتنفس، مفيش نفس، مش حاسس بنَفَسه). |
| `breathing_difficulty` | Person is struggling to breathe (نَفَسه ضيق، مش قادر ياخد نَفَسه). |
| `responds_to_voice` | Person responds when spoken to. Use no for مش بيرد، مبيردش، ما بيردش. |
| `lost_consciousness` | Person blacked out or lost consciousness (أغمى عليه، فقد الوعي، غاب عن الوعي). |
| `severe_bleeding` | Heavy, continuous or uncontrolled bleeding (بينزف جامد، الدم مش بيقف). |
| `minor_bleeding` | Small amount of bleeding (نقط دم، دم بسيط). |
| `chest_pain` | Chest pain, pressure or tightness (وجع في صدره، حاسس بضغط على صدره). |
| `seizure_or_stiffness` | Convulsions, seizure or unusual body stiffness (بيتشنج، جسمه اتخشب). |
| `sudden_weakness_or_speech_change` | Sudden weakness or change in speech (لسانه تقل فجأة، دراعه ضعف فجأة). |
| `choking` | Choking on food or an object (شرق بالأكل، حاجة وقفت في زوره). |
| `severe_pain` | Very intense pain (وجع جامد أوي، مش قادر يستحمل الوجع). |
| `road_crash` | Road collision or vehicle crash (عربيتين خبطوا في بعض). |
| `pedestrian_struck` | Vehicle hit a person on foot (عربية خبطت واحد ماشي). |
| `high_speed_or_highway` | High speed or a highway is explicitly reported (على الطريق السريع، كانت ماشية بسرعة رهيبة). |
| `fall` | Person fell (وقع، وقعت). |
| `fall_from_height` | Person fell from an elevated place (وقع من البلكونة، وقع من فوق السلم). |
| `burn_or_scald` | Burn or scald to a person (اتحرق، مية مغلية وقعت عليه). |
| `poison_or_overdose` | Possible poisoning or overdose (خد جرعة زيادة، شرب مادة سامة). |
| `caustic_or_battery_swallowed` | Swallowed a corrosive substance or a battery (بلع بطارية، شرب كلور). |
| `submersion` | Person went under water (كان تحت المية، غرق). |
| `electric_shock` | Person received an electric shock (اتكهرب، الكهرباء مسكته). |
| `labour` | Person is in labour or giving birth (بتولد، عندها طلق). |
| `gunshot_or_stab` | Person has been shot or stabbed (اتضرب بالنار، اتطعن). Accidental cutting by a machine, laser, saw or knife is not a gunshot or stab wound. |
| `patient_present` | Someone is injured or unwell. Use no if caller explicitly says everyone is unhurt and well. |
| `age_group` | Stated age group or an explicitly stated age supporting the category. |
| `victim_count` | Number of affected people. Use a category only when the caller gives a count or clear quantity. |
| `flames_visible` | Visible flames are reported (شايف نار، في لهب). Smoke alone doesn't establish flames. |
| `smoke_visible` | Visible smoke is reported (في دخان، دخان طالع). A smell alone doesn't establish visible smoke. |
| `explosion` | An explosion is reported (حصل انفجار، انفجرت). |
| `gas_or_fuel_leak` | Gas or fuel is reportedly leaking (الغاز بيسرب، في بنزين سايل). |
| `suspected_carbon_monoxide` | Caller suspects carbon monoxide or reports a carbon monoxide alarm. |
| `people_inside_or_trapped` | People are still inside the affected place or trapped (لسه جوا، محشورين). |
| `person_inside_not_answering` | A person still inside does not answer (لسه جوا ومش بيرد، محبوس ومش بيرد). |
| `everyone_out` | All affected occupants are reported out (كلهم خرجوا، كله بره). |
| `in_tunnel` | Incident is in a tunnel (جوه النفق، في النفق). |
| `structure_collapse` | A building or other structure collapsed (السقف وقع، العمارة انهارت). |
| `location_type` | Type of scene where the incident occurs. Do not use the caller's location if different. |
| `violence_in_progress` | A person is deliberately attacking someone now (بيضربه دلوقتي، لسه بيتخانقوا). Accidental injury by equipment is not violence. |
| `weapon_present` | Caller reports a weapon at the incident (معاه سكينة، ماسك مسدس، معاهم سلاح). Ordinary tools or gas cylinders count only when reportedly used to attack or threaten; carrying/delivering equipment alone is not weapon evidence. |
| `threat_to_kill` | Someone is threatening to kill (بيقول هيقتلني، هدد يموّته). |
| `threat_to_harm` | A current threat or expressed intent to deliberately physically harm people, including burning an occupied place or preventing people escaping a threatened fire (بيهدد يأذيني، عاوز يحرق الناس). Death need not be mentioned. Not accidental injury, ordinary equipment carrying, hypothetical questions or a stated denial. |
| `crime_in_progress` | Caller reports a crime happening now (بيسرقوا المحل دلوقتي). |
| `hit_and_run` | A driver fled after hitting a person or object (خبطه وهرب). |
| `road_blocked_or_hazard` | The caller reports a road blockage or traffic hazard (الطريق مقفول، في حاجة في نص الطريق). |
| `dangerous_driver` | Someone is driving dangerously (ماشي عكس الاتجاه، بيزجزج بين العربيات). |
| `missing_person` | Someone is reported missing (مش لاقيينه، اختفت). |
| `vulnerable_person_at_risk` | A vulnerable person and a risk to that person are both stated. |
| `large_crowd` | The caller describes a large crowd (ناس كتير متجمعة، زحمة ناس كبيرة). |
| `first_hand` | Caller explicitly saw or is directly witnessing the incident (أنا شايف ده، حصل قدامي). |
| `location_given` | Caller gives an identifiable incident location, or explicitly says they do not know it. |
| `has_usable_detail` | Caller provides a concrete incident detail, or explicitly says they cannot provide details. |
| `not_an_emergency` | Caller explicitly describes a non-emergency request or says the report is a joke. |
| `allergy_reported` | Caller explicitly reports a current allergy or allergic reaction (حساسية). Do not diagnose from a rash alone; medical history alone is insufficient. |
| `animal_bite` | An animal bit a person (حيوان عض حد). A chase or scratch alone is not a bite. |
| `heat_exposure` | Current incident involves exposure to intense environmental heat or sun (حر شديد، الشمس الحارقة); not fever alone. |
| `pregnancy_bleeding` | Vaginal bleeding during a stated pregnancy (حامل وعندها نزيف مهبلي). A cut elsewhere on a pregnant person does not count. |
| `diabetes_related_problem` | Caller reports a current diabetes or blood-sugar problem (هبوط سكر، السكر عالي). History of diabetes or shaking alone is insufficient. |
| `water_flooding` | Water is flooding an area (ميه بتغرق المكان). Not a fuel spill or a small unidentified puddle. |
| `chemical_spill` | A chemical substance spilled or leaked (مادة كيميائية اتكبت). Do not assume fuel, poisoning, ingestion or fire. |
| `lift_entrapment` | People are trapped in a lift/elevator (محبوسين في الأسانسير). A broken or alarming empty lift alone is insufficient. |
| `stalking_or_harassment` | Caller reports current unwanted pursuit, stalking or harassment (بيتتبعني، بيتحرش بيا). Do not assume a weapon, violence or death threat. |
| `suspicious_package` | Caller identifies a suspicious parcel/package (طرد مشبوه). An ordinary package alone is insufficient; do not assume explosives. |
| `arson_attempt` | Someone is currently deliberately starting or trying to start a destructive fire (بيحاول يولع البيت عمدا). A future threat or unknown fire cause alone is insufficient; attempts need not have flames. |
| `weapon_assault` | A person is currently attacking or attempting to strike/shoot someone with a weapon (بيضرب حد بسلاح). Carrying a weapon alone or a past video is insufficient; do not assume a wound. |

## Appendix B. Every rule and its exact conditions

There are **29 scoring rules**. These are the current draft conditions from [rules.yaml](config/rules.yaml). Alternatives are joined by OR; facts within each alternative are joined by AND.

### AMB-16: ambulance HIGH

Reported partial or complete digit amputation; provisional project policy, not a validated dispatch protocol.

- Alternative 1: `digit_amputation=yes`.

### AMB-14: ambulance HIGH

Person caught or crushed by machinery/load (owner-selected draft November 19).

- Alternative 1: `machinery_entrapment=yes`.

### AMB-15: ambulance HIGH

Chemical exposure with a reported injured or unwell person (owner-selected draft November 19).

- Alternative 1: `chemical_exposure=yes` AND `patient_present=yes`.

### FIRE-07: fire HIGH

Machinery rescue, chemical spill, confined-space danger or electrical hazard (owner-selected draft November 19).

- Alternative 1: `machinery_entrapment=yes`.
- Alternative 2: `chemical_spill=yes`.
- Alternative 3: `confined_space_incident=yes`.
- Alternative 4: `electrical_hazard=yes`.

### AMB-01: ambulance CRITICAL

Caller reports absent breathing.

- Alternative 1: `breathing_absent=yes`.

### AMB-02: ambulance CRITICAL

Does not respond to voice.

- Alternative 1: `responds_to_voice=no`.

### AMB-03: ambulance CRITICAL

Choking with loss of consciousness.

- Alternative 1: `choking=yes` AND `lost_consciousness=yes`.

### AMB-04: ambulance CRITICAL

Severe bleeding or gunshot/stab wound.

- Alternative 1: `severe_bleeding=yes`.
- Alternative 2: `gunshot_or_stab=yes`.

### AMB-05: ambulance CRITICAL

Highway or high-speed pedestrian impact.

- Alternative 1: `pedestrian_struck=yes` AND `high_speed_or_highway=yes`.

### AMB-06: ambulance CRITICAL

People inside or trapped with flames or collapse.

- Alternative 1: `people_inside_or_trapped=yes` AND `flames_visible=yes`.
- Alternative 2: `people_inside_or_trapped=yes` AND `structure_collapse=yes`.

### AMB-07: ambulance CRITICAL

Person inside not answering with flames or smoke.

- Alternative 1: `person_inside_not_answering=yes` AND `flames_visible=yes`.
- Alternative 2: `person_inside_not_answering=yes` AND `smoke_visible=yes`.

### AMB-08: ambulance HIGH

Serious symptoms or causes listed in the build plan.

- Alternative 1: `chest_pain=yes`.
- Alternative 2: `breathing_difficulty=yes`.
- Alternative 3: `sudden_weakness_or_speech_change=yes`.
- Alternative 4: `poison_or_overdose=yes`.
- Alternative 5: `caustic_or_battery_swallowed=yes`.
- Alternative 6: `submersion=yes`.
- Alternative 7: `fall_from_height=yes`.

### AMB-09: ambulance HIGH

Crash or pedestrian impact with no reported patient-state information.

- Alternative 1: `road_crash=yes` AND all these flags are unknown: `patient_present`, `breathing_absent`, `breathing_difficulty`, `responds_to_voice`, `lost_consciousness`, `severe_bleeding`, `minor_bleeding`, `chest_pain`, `seizure_or_stiffness`, `sudden_weakness_or_speech_change`, `choking`, `severe_pain`.
- Alternative 2: `pedestrian_struck=yes` AND all these flags are unknown: `patient_present`, `breathing_absent`, `breathing_difficulty`, `responds_to_voice`, `lost_consciousness`, `severe_bleeding`, `minor_bleeding`, `chest_pain`, `seizure_or_stiffness`, `sudden_weakness_or_speech_change`, `choking`, `severe_pain`.

Uncertainty review reason: Patient condition is unknown after a reported impact; confirm injury and responsiveness.

### AMB-10: ambulance HIGH

Infant with any reported cause flag (build-plan starter rule).

- Alternative 1: `age_group=infant` AND `road_crash=yes`.
- Alternative 2: `age_group=infant` AND `pedestrian_struck=yes`.
- Alternative 3: `age_group=infant` AND `high_speed_or_highway=yes`.
- Alternative 4: `age_group=infant` AND `fall=yes`.
- Alternative 5: `age_group=infant` AND `fall_from_height=yes`.
- Alternative 6: `age_group=infant` AND `burn_or_scald=yes`.
- Alternative 7: `age_group=infant` AND `poison_or_overdose=yes`.
- Alternative 8: `age_group=infant` AND `caustic_or_battery_swallowed=yes`.
- Alternative 9: `age_group=infant` AND `submersion=yes`.
- Alternative 10: `age_group=infant` AND `electric_shock=yes`.
- Alternative 11: `age_group=infant` AND `labour=yes`.
- Alternative 12: `age_group=infant` AND `gunshot_or_stab=yes`.

### AMB-11: ambulance MEDIUM

Burns, falls, severe pain or minor bleeding; higher rules take precedence.

- Alternative 1: `burn_or_scald=yes`.
- Alternative 2: `fall=yes`.
- Alternative 3: `severe_pain=yes`.
- Alternative 4: `minor_bleeding=yes`.

### AMB-12: ambulance HIGH

Electric shock with loss of consciousness (rubric HIGH).

- Alternative 1: `electric_shock=yes` AND `lost_consciousness=yes`.

### AMB-13: ambulance HIGH

Smoke with a person still inside (rubric general rule 4).

- Alternative 1: `smoke_visible=yes` AND `people_inside_or_trapped=yes`.

### FIRE-01: fire CRITICAL

Flames or smoke with people inside or a person not answering inside.

- Alternative 1: `flames_visible=yes` AND `people_inside_or_trapped=yes`.
- Alternative 2: `smoke_visible=yes` AND `people_inside_or_trapped=yes`.
- Alternative 3: `flames_visible=yes` AND `person_inside_not_answering=yes`.
- Alternative 4: `smoke_visible=yes` AND `person_inside_not_answering=yes`.

### FIRE-02: fire CRITICAL

Building fire or smoke with evacuation explicitly incomplete or unconfirmed.

- Alternative 1: `flames_visible=yes` AND `location_type=building` AND `everyone_out=no`.
- Alternative 2: `smoke_visible=yes` AND `location_type=building` AND `everyone_out=no`.
- Alternative 3: `flames_visible=yes` AND `location_type=building` AND all these flags are unknown: `everyone_out`.
- Alternative 4: `smoke_visible=yes` AND `location_type=building` AND all these flags are unknown: `everyone_out`.

Uncertainty review reason: Building occupancy/evacuation is unconfirmed; do not assume everyone is out.

### FIRE-03: fire CRITICAL

Crash with flames, fire/smoke in a tunnel, or structural collapse.

- Alternative 1: `road_crash=yes` AND `flames_visible=yes`.
- Alternative 2: `flames_visible=yes` AND `in_tunnel=yes`.
- Alternative 3: `smoke_visible=yes` AND `in_tunnel=yes`.
- Alternative 4: `structure_collapse=yes`.

### FIRE-04: fire HIGH

Active flames, explosion, or fuel leak after a crash.

- Alternative 1: `flames_visible=yes`.
- Alternative 2: `explosion=yes`.
- Alternative 3: `gas_or_fuel_leak=yes` AND `road_crash=yes`.

### FIRE-05: fire HIGH

Visible smoke inside a building (rubric HIGH); higher rules take precedence.

- Alternative 1: `smoke_visible=yes` AND `location_type=building`.

### FIRE-06: fire MEDIUM

Reported gas/fuel leak or suspected carbon monoxide; higher rules take precedence.

- Alternative 1: `gas_or_fuel_leak=yes`.
- Alternative 2: `suspected_carbon_monoxide=yes`.

### POL-01: police CRITICAL

Weapon, ongoing violence, current threat of deliberate harm, attempted arson or weapon assault (owner correction November 19).

- Alternative 1: `weapon_present=yes`.
- Alternative 2: `violence_in_progress=yes`.
- Alternative 3: `threat_to_kill=yes`.
- Alternative 4: `threat_to_harm=yes`.
- Alternative 5: `arson_attempt=yes`.
- Alternative 6: `weapon_assault=yes`.

### POL-02: police HIGH

Ongoing crime, hit-and-run, dangerous driver, missing or vulnerable person.

- Alternative 1: `crime_in_progress=yes`.
- Alternative 2: `hit_and_run=yes`.
- Alternative 3: `dangerous_driver=yes`.
- Alternative 4: `missing_person=yes`.
- Alternative 5: `vulnerable_person_at_risk=yes`.

### POL-03: police HIGH

Road crash with a reported patient/injury indicator.

- Alternative 1: `road_crash=yes` AND `patient_present=yes`.
- Alternative 2: `road_crash=yes` AND `breathing_absent=yes`.
- Alternative 3: `road_crash=yes` AND `breathing_difficulty=yes`.
- Alternative 4: `road_crash=yes` AND `responds_to_voice=no`.
- Alternative 5: `road_crash=yes` AND `lost_consciousness=yes`.
- Alternative 6: `road_crash=yes` AND `severe_bleeding=yes`.
- Alternative 7: `road_crash=yes` AND `minor_bleeding=yes`.
- Alternative 8: `road_crash=yes` AND `chest_pain=yes`.
- Alternative 9: `road_crash=yes` AND `seizure_or_stiffness=yes`.
- Alternative 10: `road_crash=yes` AND `sudden_weakness_or_speech_change=yes`.
- Alternative 11: `road_crash=yes` AND `choking=yes`.
- Alternative 12: `road_crash=yes` AND `severe_pain=yes`.
- Alternative 13: `road_crash=yes` AND `burn_or_scald=yes`.
- Alternative 14: `road_crash=yes` AND `gunshot_or_stab=yes`.

### POL-04: police HIGH

Road hazard on a highway or in a tunnel.

- Alternative 1: `road_blocked_or_hazard=yes` AND `high_speed_or_highway=yes`.
- Alternative 2: `road_blocked_or_hazard=yes` AND `in_tunnel=yes`.

### POL-05: police MEDIUM

Fire cordon at a building or explicit road incident.

- Alternative 1: `flames_visible=yes` AND `location_type=building`.
- Alternative 2: `flames_visible=yes` AND `road_crash=yes`.
- Alternative 3: `flames_visible=yes` AND `road_blocked_or_hazard=yes`.
- Alternative 4: `flames_visible=yes` AND `high_speed_or_highway=yes`.
- Alternative 5: `flames_visible=yes` AND `in_tunnel=yes`.

### POL-06: police MEDIUM

Crash blocking a road with explicit absence of patients (rubric MEDIUM).

- Alternative 1: `road_crash=yes` AND `road_blocked_or_hazard=yes` AND `patient_present=no`.

## Appendix C. Every configured review alert

There are **17 review alerts**. Each triggers when its flag is yes. These questions are candidates: earlier questions and the two-question limit can prevent a specific question from appearing.

| Flag | Review reason | English question | Egyptian Arabic question |
| --- | --- | --- | --- |
| `digit_amputation` | Reported digit amputation triggers draft HIGH ambulance only; confirm the extent, bleeding and any ongoing entrapment separately. | Is the finger or toe partly/completely cut off, how much bleeding is there, and is anyone still caught? | الصباع اتقطع جزئيا أو بالكامل؟ في نزيف قد إيه وفي حد لسه محشور؟ |
| `machinery_entrapment` | Machinery or load entrapment triggers draft HIGH ambulance and rescue rules; confirm injury and rescue details. | Is anyone still caught, and do they respond when spoken to? | في حد لسه محشور وبيرد لما بتكلموه؟ |
| `chemical_exposure` | Chemical exposure with a reported patient triggers draft HIGH ambulance; do not infer poisoning or injury severity. | What substance contacted the person, and what symptoms are reported? | إيه المادة اللي اتعرض لها الشخص وعنده أعراض إيه؟ |
| `confined_space_incident` | Confined-space danger triggers draft HIGH rescue; gas and oxygen deficiency remain unconfirmed. | What is known about the person inside from your current position? | إيه اللي تعرفه عن حالة الشخص اللي جوه من مكانك الحالي؟ |
| `electrical_hazard` | Electrical hazard triggers draft HIGH fire/rescue; contact injury and flames must be established separately. | Has anyone contacted the equipment, and are flames or smoke reported? | في حد لمس المعدة وفي لهب أو دخان؟ |
| `allergy_reported` | Reported allergy needs dispatcher assessment; no standalone urgency rule is approved. | Is the person having trouble breathing? | الشخص عنده صعوبة في التنفس؟ |
| `animal_bite` | Animal bite needs dispatcher assessment; existing injury rules still apply. | What animal bit them, and where is the injury? | إيه الحيوان اللي عضه ومكان الإصابة فين؟ |
| `heat_exposure` | Heat exposure needs dispatcher assessment; no standalone urgency rule is approved. | Does the person respond when spoken to? | الشخص بيرد لما بتكلموه؟ |
| `pregnancy_bleeding` | Bleeding in pregnancy needs dispatcher assessment; severity must not be assumed. | How much bleeding is there, and is it continuing? | كمية النزيف قد إيه ولسه مستمر؟ |
| `diabetes_related_problem` | Reported blood-sugar problem needs dispatcher assessment; symptoms do not confirm a diagnosis. | Does the person respond when spoken to? | الشخص بيرد لما بتكلموه؟ |
| `water_flooding` | Flooding needs dispatcher assessment of rescue needs; no standalone urgency rule is approved. | Is anyone trapped or in the water? | في حد محبوس أو جوه الميه؟ |
| `chemical_spill` | Chemical spill triggers draft HIGH fire/rescue; do not assume gas, flames or poisoning. | What substance spilled, and has anyone been exposed? | إيه المادة اللي اتكبت وفي حد اتعرض لها؟ |
| `lift_entrapment` | Lift entrapment needs dispatcher assessment of rescue needs; existing danger rules still apply. | Is anyone hurt or having trouble breathing inside? | في حد جوه مصاب أو مش عارف يتنفس؟ |
| `stalking_or_harassment` | Reported stalking or harassment needs dispatcher assessment; existing violence and weapon rules still apply. | Is the person nearby now, and what are they doing? | الشخص قريب منك دلوقتي وبيعمل إيه؟ |
| `suspicious_package` | Suspicious package needs dispatcher assessment; explosives are not established. | Where exactly is the package and what can you see from your current position? | الطرد فين بالظبط وشايف إيه من مكانك الحالي؟ |
| `arson_attempt` | Reported deliberate fire-setting needs dispatcher assessment; an attempt does not establish flames. | Can you see flames, and is anyone still inside? | شايف لهب وفي حد لسه جوه؟ |
| `weapon_assault` | Reported weapon attack needs dispatcher assessment; a wound must not be assumed. | Has anyone been struck or injured? | في حد اتضرب أو اتصاب؟ |

## Appendix D. Every configured recommendation

These are draft advisory strings displayed by the application; they do not execute dispatch.

| Service | Level | Displayed recommendation |
| --- | --- | --- |
| ambulance | NONE | No ambulance rule matched. Confirm the need with the dispatcher. |
| ambulance | LOW | Phone advice. |
| ambulance | MEDIUM | Do not send by default. Advise going to hospital; send only if no transport or condition worsens. |
| ambulance | HIGH | Send. If the report is vague, confirm with one question first. |
| ambulance | CRITICAL | Send now. |
| fire | NONE | No fire rule matched. Confirm the need with the dispatcher. |
| fire | LOW | Advice. |
| fire | MEDIUM | Send one unit to check, or advise and call back. |
| fire | HIGH | Send. |
| fire | CRITICAL | Send now. |
| police | NONE | No police rule matched. Confirm the need with the dispatcher. |
| police | LOW | Take a report. |
| police | MEDIUM | Send when a unit is free. |
| police | HIGH | Send. |
| police | CRITICAL | Send now. Other services wait until the scene is safe. |

**Alternative ambulance wording when HIGH is below the configured threshold:** Below the configured ambulance sending threshold. Human dispatcher to review and confirm the response.
