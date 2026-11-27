"""Local, provisional evaluation of bilingual synthetic reports with partial annotations."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import math
from pathlib import Path
import re
import statistics
import time
import unicodedata
from typing import get_args

from .extract import PROMPT_VERSION, extract_flags, understand, unsure_flags
from .load_data import load_workbook_reports
from .rules import load_config, score_flags
from .schema import BinaryValue, CATEGORICAL_VALUES, FLAG_DEFINITIONS
from .smoke import DEFAULT_MODEL, request


def normalized(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_saved_text(path):
    content = path.read_bytes()
    return content.decode("utf-16" if content.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")


def load_cases(path):
    batch = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = batch["cases"]
    if not cases or batch.get("annotation_status") != "synthetic-provisional":
        raise ValueError("Expected a nonempty, explicitly provisional synthetic batch")
    ids, texts = set(), set()
    for case in cases:
        if not case["id"] or case["id"] in ids or case["split"] not in ("development", "holdout"):
            raise ValueError("Invalid/duplicate case ID or split")
        ids.add(case["id"])
        if set(case["reports"]) != {"en", "ar-EG"}:
            raise ValueError("Keep both languages together in each scenario")
        for report in case["reports"].values():
            if not isinstance(report, str) or not normalized(report) or normalized(report) in texts:
                raise ValueError("Empty or repeated report")
            texts.add(normalized(report))
        if case["category"] not in case["expected"]:
            raise ValueError("Every case needs an annotated target flag")
        for flag, value in case["expected"].items():
            if flag not in FLAG_DEFINITIONS or value not in get_args(CATEGORICAL_VALUES.get(flag, BinaryValue)):
                raise ValueError(f"Invalid expected observation: {flag}={value}")
    return cases


def audit_novelty(cases, root, registry):
    """Check accessible project texts; cannot establish absence from model pretraining."""
    references = []
    workbook = load_workbook_reports(root / "Final V_1.xlsx")
    for row in (*workbook.proposals, *workbook.invented):
        references.extend(((row.scenario_id + ":en", row.english), (row.scenario_id + ":ar-EG", row.arabic)))
    for path in sorted((root / "src/najda").glob("prompt_*.md")):
        references.extend((path.name, text) for text in re.findall(r"Report: (.+)", path.read_text(encoding="utf-8")))
    for path in sorted((root / "tests").rglob("*.json")):
        def strings(value):
            if isinstance(value, str):
                yield value
            elif isinstance(value, list):
                for item in value:
                    yield from strings(item)
            elif isinstance(value, dict):
                for item in value.values():
                    yield from strings(item)
        references.extend((path.name, text) for text in strings(json.loads(path.read_text(encoding="utf-8"))))
    # Also catch full texts embedded in Python tests and historical extraction logs.
    blobs = [(str(p.relative_to(root)), normalized(read_saved_text(p)))
             for p in [*sorted((root / "tests").glob("*.py")), *sorted(root.glob("najda-extraction-results*.txt"))]]
    if registry.exists():
        references.extend((item["id"], item["text"]) for item in
                          (json.loads(line) for line in registry.read_text(encoding="utf-8").splitlines()))
    seen = [(label, normalized(text), set(normalized(text).split())) for label, text in references]
    near = []
    for case in cases:
        for language, report in case["reports"].items():
            label = case["id"] + ":" + language
            text = normalized(report)
            tokens = set(text.split())
            for old_label, old_text, old_tokens in seen:
                if text == old_text:
                    raise ValueError(f"Repeated report: {label} duplicates {old_label}")
                similarity = len(tokens & old_tokens) / len(tokens | old_tokens) if old_tokens else 0
                if similarity >= .70:
                    near.append({"case": label, "reference": old_label, "token_jaccard": round(similarity, 3)})
            for filename, blob in blobs:
                if text in blob:
                    raise ValueError(f"Report already present in {filename}: {label}")
            seen.append((label, text, tokens))
    return {"prior_reference_strings": len(references), "texts_checked": len(cases) * 2,
            "normalized_duplicates": 0, "near_matches_for_review": near,
            "limit": "Lexical screening only; semantic novelty and absence from pretraining are not guaranteed."}


def compare(case, flags, error=None):
    return [{"flag": flag, "expected": value,
             "actual": flags.get(flag, {}).get("value", "unknown") if error is None else "EXTRACTION_ERROR"}
            for flag, value in case["expected"].items()
            if error is not None or flags.get(flag, {}).get("value", "unknown") != value]


def summarize(records):
    valid = [r for r in records if r["error"] is None]
    target = Counter()
    categories, languages = defaultdict(Counter), defaultdict(Counter)
    checks = sum(len(r["expected"]) for r in records)
    failures = [issue for r in records for issue in r["mismatches"]]
    raw_known = raw_bad_quotes = 0
    for r in records:
        target_ok = not any(m["flag"] == r["category"] for m in r["mismatches"])
        expected = r["expected"][r["category"]]
        target[expected + "_total"] += 1
        target[expected + "_correct"] += target_ok
        for group in (categories[r["category"]], languages[r["language"]]):
            group["texts"] += 1
            group["target_correct"] += target_ok
            group["checks"] += len(r["expected"])
            group["checks_correct"] += len(r["expected"]) - len(r["mismatches"])
        for reply in r["raw_replies"]:
            try:
                observations = json.loads(reply["message"]["content"])
                observations = observations.values() if isinstance(observations, dict) else observations
                for obs in observations:
                    if isinstance(obs, dict) and obs.get("value") != "unknown":
                        raw_known += 1
                        quote = obs.get("evidence")
                        raw_bad_quotes += not isinstance(quote, str) or not quote.strip() or quote not in r["report"]
            except (KeyError, TypeError, ValueError):
                pass
    pairs = defaultdict(dict)
    for r in valid:
        pairs[r["id"]][r["language"]] = r
    paired = [pair for pair in pairs.values() if set(pair) == {"en", "ar-EG"}]
    times = sorted(r["latency_ms"] for r in records)
    return {
        "status": "PROVISIONAL synthetic partial-annotation results; not clinical accuracy",
        "texts": len(records), "extraction_successes": len(valid), "extraction_failures": len(records) - len(valid),
        "target_counts": dict(target), "checks": checks, "checks_correct": checks - len(failures),
        "texts_with_all_annotated_checks_correct": sum(not r["mismatches"] for r in records),
        "false_assertions_on_expected_unknown": sum(f["expected"] == "unknown" and f["actual"] != "EXTRACTION_ERROR" for f in failures),
        "raw_known_observations_all_attempts": raw_known, "raw_nonverbatim_quotes_all_attempts": raw_bad_quotes,
        "final_cleared_flags": sum(len(r["cleared_flags"]) for r in records),
        "retried_texts": sum(len(r["raw_replies"]) > 1 for r in records),
        "latency_ms_median": round(statistics.median(times), 1) if times else None,
        "latency_ms_p95": times[max(0, math.ceil(.95 * len(times)) - 1)] if times else None,
        "complete_language_pairs": len(paired),
        "pairs_with_service_level_disagreement": sum(p["en"]["levels"] != p["ar-EG"]["levels"] for p in paired),
        "by_category": dict(categories), "by_language": dict(languages),
    }


def run(cases, output, root, dataset):
    config, recommendations = load_config(root / "config")
    output.parent.mkdir(parents=True, exist_ok=True)
    files = [*sorted((root / "src/najda").glob("*.py")), *sorted((root / "src/najda").glob("prompt_*.md")),
             *sorted((root / "config").glob("*.yaml"))]
    metadata = {"started_utc": datetime.now(timezone.utc).isoformat(), "dataset_sha256": digest(dataset.read_bytes()),
                "model": DEFAULT_MODEL, "prompt_version": PROMPT_VERSION,
                "code_sha256": {str(p.relative_to(root)): digest(p.read_bytes()) for p in files},
                "ollama_models": request("GET", "/api/tags"), "scenarios": len(cases),
                "splits": dict(Counter(c["split"] for c in cases))}
    if output.exists() or output.with_suffix(".manifest.json").exists():
        raise ValueError("Run output already exists; choose a new name to preserve the previous run")
    output.with_suffix(".manifest.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    records = []
    with output.open("x", encoding="utf-8") as stream:
        for case in cases:
            for language, report in case["reports"].items():
                raw, cleared = [], []
                started = time.perf_counter()
                observations, levels, reviews, error, notes = {}, {}, [], None, []
                try:
                    notes = understand(report)
                    flags = extract_flags(report, on_cleanup=cleared.extend, on_reply=raw.append, notes=notes)
                    unsure = unsure_flags(raw[-1]) if raw else ()
                    result = score_flags(report, flags, config, recommendations, language=language, uncertain=unsure)
                    observations = result.flags
                    levels = {key: value.level.value for key, value in result.services.items()}
                    reviews = result.review_reasons
                except (OSError, HTTPException, RuntimeError, ValueError) as exc:
                    error = str(exc)
                record = {"id": case["id"], "split": case["split"], "category": case["category"],
                          "language": language, "report": report, "expected": case["expected"],
                          "flags": observations, "levels": levels, "review_reasons": reviews,
                          "error": error, "cleared_flags": cleared, "raw_replies": raw, "understanding": notes,
                          "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                          "mismatches": compare(case, observations, error)}
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                records.append(record)
                print(f"{len(records)}/{len(cases)*2} {case['id']} {language}: "
                      f"{len(record['mismatches'])} check mismatch(es)" + (" EXTRACTION ERROR" if error else ""), flush=True)
    summary = summarize(records)
    output.with_suffix(".summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--split", choices=("development", "holdout"), default="development")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--register", action="store_true", help="Novelty-check and append new batch to the local no-repeat registry; no inference")
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--limit", type=int, help="Development pilot only; counts bilingual scenarios")
    args = parser.parse_args()
    cases = load_cases(args.dataset)
    if args.register:
        registry = args.root / "eval/seen-reports.jsonl"
        audit = audit_novelty(cases, args.root, registry)
        if audit["near_matches_for_review"]:
            raise ValueError(f"Near duplicates require rewriting before registration: {audit}")
        registry.parent.mkdir(parents=True, exist_ok=True)
        with registry.open("a", encoding="utf-8") as stream:
            for case in cases:
                for language, report in case["reports"].items():
                    stream.write(json.dumps({"batch": args.dataset.stem, "id": case["id"] + ":" + language,
                                             "text": report, "normalized_sha256": digest(normalized(report).encode())}, ensure_ascii=False) + "\n")
        args.dataset.with_suffix(".novelty.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
        print(json.dumps(audit, indent=2))
        return
    print(f"Validated {len(cases)} bilingual scenarios: {dict(Counter(c['split'] for c in cases))}", flush=True)
    if args.check_only:
        return
    if args.output is None:
        parser.error("--output required for inference")
    cases = [c for c in cases if c["split"] == args.split]
    if args.limit is not None:
        if args.split != "development" or args.limit < 1:
            parser.error("--limit must be positive and is allowed only for development")
        cases = cases[:args.limit]
    if not cases:
        parser.error("Selected split has no scenarios")
    run(cases, args.output, args.root, args.dataset)


if __name__ == "__main__":
    main()
