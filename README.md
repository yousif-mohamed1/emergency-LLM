# Najda | نجدة

Najda is a graduation project that explores how to read an emergency report written in Egyptian Arabic or English. It runs locally, extracts what the caller said, and applies draft rules to suggest a separate urgency level for ambulance, fire/rescue, and police. A reviewer can trace a suggestion back to the caller’s words and the rule that fired.

**Research prototype.** The rules and model outputs require human review. Najda has no connection to emergency services, and its recommendations have not been clinically or operationally validated.

## An example

Imagine a caller writes, “The machine severed the worker's finger and his hand is still trapped inside.” Two details matter independently. The digit injury matches a draft ambulance rule. The words “still trapped inside” also support a fire/rescue response. The bilingual test fixture records how changing that detail should affect the result. [See the English and Egyptian Arabic cases](tests/fixtures/digit_injury_cases.json).

| Synthetic report detail | Ambulance | Fire/rescue | Police |
| --- | --- | --- | --- |
| The machine cut off a finger. Ongoing entrapment is unknown. | HIGH | NONE | NONE |
| The machine severed a finger and the hand is still trapped. | HIGH | HIGH | NONE |

These are expected outputs under the project's draft rules. `NONE` means no rule matched for that service. Silence about a hazard leaves it unknown.

## Run the local interface

You need Python 3.10 or later and [Ollama](https://ollama.com/download). On Windows, open PowerShell in the repository folder. Start Ollama, then run the following commands.

```powershell
.\Setup-NAJDA.cmd
ollama pull qwen3.5:4b
.\Start-NAJDA.cmd
```

The setup script creates a virtual environment and installs the Python dependencies. The launcher opens [the local interface](http://127.0.0.1:8765). Paste a synthetic report, choose the language for follow-up questions, and run the analysis. The result includes service levels, evidence quotes, matched rules, and questions. You can export it as JSON. The interface does not automatically save submitted reports.

If the interface reports that Ollama is unavailable, check that Ollama is running and that `ollama list` shows `qwen3.5:4b`. The application connects to Ollama on `127.0.0.1:11434`. Model weights are downloaded separately.

## How a report becomes a recommendation

1. **Read the report.** In the browser workflow, a first model pass interprets phrases in context, including who said or did something, whether it happened, and whether the caller denied it or expressed uncertainty.
2. **Extract observations.** The local Qwen model uses prompt v11 and a structured schema. The extractor checks evidence against the original spelling. A quote can be verbatim and still be misunderstood. [Extractor](src/najda/extract.py) · [Prompt](src/najda/prompt_v11.md)
3. **Score each service.** Python applies text checks and configurable rules to the verified observations. The draft policy is version `v1.9-caller-patient`, with ambulance recommendations at HIGH and CRITICAL. [Scoring code](src/najda/rules.py) · [Rules](config/rules.yaml) · [Recommendation text](config/recommendations.yaml)
4. **Show the reasoning.** The interface returns matched rules, known flags, review reasons, and up to two follow-up questions. The JSON export also includes the model and rule versions. [Local server](src/najda/web.py)

## Tests and evaluation

From the repository folder after setup, run the unit tests and validate the bilingual dataset. Both commands work without a running model.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 -m najda.evaluate eval/datasets/fresh-2026-11-18.json --check-only
```

The evaluation set contains 100 synthetic scenarios, each written in both languages. Both versions of a scenario stay in the same split, with 70 scenarios for development and 30 held out. Annotations cover selected facts only.

One recorded Qwen3.5 4B / prompt v11 **development** run completed all 140 texts. It matched **361 of 434** annotated checks. All selected checks matched on **87 of 140** texts, and **20 of 70** translation pairs received different service levels. These results measure extraction and bilingual consistency on this dataset. Performance on real Egyptian emergency calls remains unmeasured. [Run summary](eval/reports/qwen35-v11-understand4-development.summary.json) · [Run manifest](eval/reports/qwen35-v11-understand4-development.manifest.json) · [Evaluation guide](eval/README.md)

## Explore the project

| Location | What you’ll find |
| --- | --- |
| [src/najda](src/najda) | Extraction, schema, evidence checks, scoring, evaluation CLI, and browser interface |
| [config](config) | Editable draft routing rules and advisory text |
| [tests](tests) | Unit tests and bilingual regression cases for injuries, industrial hazards, and intentional harm |
| [Evaluation datasets](eval/datasets) | Paired synthetic reports, expected observations, and split assignments |
| [Source workbook](Final%20V_1.xlsx) | Bilingual scenario workbook and original draft rubric |
| [fine-tuned](fine-tuned) | Separate QLoRA experiment, training data, scripts, and cloud notebook. The main application loads the Ollama model specified above. |
| [Graphify report](graphify-out/GRAPH_REPORT.md) | Historical map of the code and documentation, with coverage limits |
| [Design decisions](docs/rules-decisions.md) · [Changelog](CHANGELOG.md) | Why the draft rules were chosen and how behavior evolved |
