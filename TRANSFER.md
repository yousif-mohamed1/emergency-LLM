# Move NAJDA to another PC

This archive contains the source code, local browser interface, rules, prompts, tests, documentation, unchanged workbook and the fresh bilingual evaluation batch/results. Keep `eval/seen-reports.jsonl` so future batches can reject reused texts. It does not contain Python, a virtual environment, Ollama, or the Qwen model weights. Initial setup needs an internet connection; report inference stays local afterward.

## Windows setup

1. Extract the complete `najda-triage` folder from the ZIP to a writable folder. Do not run it inside the ZIP.
2. Install Python 3.10 or newer with the `py` launcher and install Ollama from its official Windows download page: https://ollama.com/download/windows.
3. Double-click `Setup-NAJDA.cmd`. It creates `.venv` and installs this project's Python dependencies.
4. Open Ollama, then run `ollama pull qwen3.5:4b` in PowerShell. Model weights are downloaded separately.
5. Double-click `Start-NAJDA.cmd`. It opens `http://127.0.0.1:8765`. Keep the server window open; Ctrl+C stops it.

The interface has English and Egyptian Arabic examples, an Analyze button, separate service recommendations, evidence/review sections and an Export JSON button. Export includes the original report; store exported files appropriately. Text is held in memory during analysis and is not saved automatically.

From PowerShell in the extracted folder:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 -m najda.extract --workbook ".\Final V_1.xlsx" --limit 3
.\.venv\Scripts\python.exe -X utf8 launch.py --open
```

If port 8765 is already in use, stop the previous NAJDA server or run `launch.py --open --port 8766`. Restart the server after updates. Recreate the environment on the new PC; do not copy `.venv` between machines.

## Hardware and integration

The original laptop ran Qwen3 4B fully on its RTX 3060 Laptop GPU at 4096 context. Verify with `ollama ps` on the destination while inference is running; speed and GPU fit on another PC have not been measured.

This interface binds only to loopback. It is not a published multi-user backend. Integration with the wider system still needs a deployment API, authentication and agreed failure handling. The workbook is a test/reference dataset, not required for each interactive request. Do not modify its source labels as part of migration.

## Limits

Recommendations are advisory research output. NONE means no rule matched, not confirmed safety. Extraction may miss or misinterpret facts even when every quote is verbatim. The latest extraction changes were selected on a separate development split; semantic errors still occur. See `docs/evaluation-2026-11-18.md` for measured results and remaining misses. Full reviewed accuracy evaluation, automatic production/UI logs, baseline fallback and multi-turn handling remain outstanding. The evaluation command separately writes synthetic inputs and raw replies locally under `eval/reports`. Browser visual verification was blocked by the Computer Use safeguard; Python/API tests passed.

The newest `najda-triage-police-fix-2026-11-19.zip` includes prompt v8 and rules v1.2-intentional-harm. Older evaluation archives do not include this police correction. See `docs/police-harm-fix-2026-11-19.md` for its 19/20 targeted local check results and remaining false positive.
