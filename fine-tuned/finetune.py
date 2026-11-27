"""Build fine-tuning data and compare extractors. Reads src/najda; never modifies it.

  python fine-tuned/finetune.py build
  python fine-tuned/finetune.py eval --model qwen3.5:4b --cases fine-tuned/data/eval_heldout_flags.jsonl --output fine-tuned/reports/base-heldout.jsonl
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sys
import time
from typing import get_args

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from najda.evaluate import audit_novelty  # noqa: E402
from najda.extract import CONTEXT_TOKENS, system_prompt  # noqa: E402
from najda.schema import BinaryValue, CATEGORICAL_VALUES, FLAG_DEFINITIONS, Flags  # noqa: E402
from najda.smoke import request  # noqa: E402

LANGUAGES = ("en", "ar-EG")
# The production prompt is "<instructions>\n\nFlags\n- name: definition ...": train on the same shape.
INSTRUCTIONS = system_prompt().split("\n\nFlags\n")[0]


def allowed(flag):
    return get_args(CATEGORICAL_VALUES.get(flag, BinaryValue))


def prompt(definitions):
    return INSTRUCTIONS + "\n\nFlags\n" + "\n".join(f"- {name}: {text}" for name, text in definitions.items())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def validate_sources(records):
    """Every label must be a valid value with an exact quote, and both languages must agree."""
    ids = set()
    for record in records:
        rid = record.get("id")
        if not rid or rid in ids or not record.get("template"):
            raise ValueError(f"Missing/duplicate id or template: {rid}")
        ids.add(rid)
        if set(record["reports"]) != set(LANGUAGES) or set(record["labels"]) != set(LANGUAGES):
            raise ValueError(f"{rid}: needs both languages")
        values = {lang: {f: v for f, (v, _) in record["labels"][lang].items()} for lang in LANGUAGES}
        if values["en"] != values["ar-EG"]:
            raise ValueError(f"{rid}: English and Arabic labels disagree")
        for lang in LANGUAGES:
            report, known = record["reports"][lang], {}
            for flag, (value, evidence) in record["labels"][lang].items():
                if flag not in FLAG_DEFINITIONS or value not in allowed(flag):
                    raise ValueError(f"{rid} {lang}: invalid {flag}={value}")
                if not evidence.strip() or evidence not in report:
                    raise ValueError(f"{rid} {lang}: {flag} quote is not verbatim: {evidence!r}")
                if value != "unknown":
                    known[flag] = {"value": value, "evidence": evidence, "said_by_caller": True}
            Flags.model_validate(known)
    return records


def validate_changed(cases):
    for case in cases:
        if case["flag"] not in FLAG_DEFINITIONS or case["expected"] not in allowed(case["flag"]):
            raise ValueError(f"{case['id']}: invalid flag or expected value")
        if set(case["reports"]) != set(LANGUAGES) or not case["definition"].strip():
            raise ValueError(f"{case['id']}: needs both languages and a definition")
    return cases


def answer(report, label, shown):
    """Assistant reply in extract.py's wire format, facts in report order."""
    facts = [(report.find(evidence), {"evidence": evidence, "flag": shown[flag], "value": value,
                                      "said_by_caller": value != "unknown"})
             for flag, (value, evidence) in label.items() if flag in shown]
    return json.dumps([fact for _, fact in sorted(facts, key=lambda item: item[0])], ensure_ascii=False)


def choose_flags(rng, label, pool, include_all, size):
    labeled = [flag for flag in label if flag in pool]
    chosen = [flag for flag in labeled if include_all or rng.random() < 0.7]
    others = [flag for flag in pool if flag not in label]
    chosen += rng.sample(others, max(0, min(len(others), size - len(chosen))))
    rng.shuffle(chosen)
    return chosen


def eval_case(case_id, kind, lang, report, label, listed, targets):
    return {"id": case_id, "set": kind, "language": lang, "report": report,
            "definitions": {flag: FLAG_DEFINITIONS[flag] for flag in listed},
            "expected": {flag: label[flag][0] if flag in label else "unknown" for flag in listed},
            "targets": targets}


def build(out=HERE / "data", variants=4, seed=13, rename_rate=0.1, full_rate=0.1, allow_near=False):
    rng = random.Random(seed)
    holdout = set(json.loads((HERE / "holdout.json").read_text(encoding="utf-8"))["flags"])
    if not holdout <= set(FLAG_DEFINITIONS):
        raise ValueError("holdout.json names an unknown flag")
    sources = validate_sources([r for p in sorted((HERE / "source").glob("*.jsonl")) for r in read_jsonl(p)])
    changed = validate_changed(json.loads((HERE / "changed_definitions.json").read_text(encoding="utf-8"))["cases"])
    novelty = audit_novelty([{"id": c["id"], "reports": c["reports"]} for c in (*sources, *changed)],
                            ROOT, ROOT / "eval/seen-reports.jsonl")
    if novelty["near_matches_for_review"] and not allow_near:
        raise ValueError(f"Near-duplicate texts; rewrite them or pass --allow-near: {novelty['near_matches_for_review']}")

    pool = [flag for flag in FLAG_DEFINITIONS if flag not in holdout]
    held = [r for r in sources if any(f in holdout and v != "unknown" for f, (v, _) in r["labels"]["en"].items())]
    rest = [r for r in sources if r not in held]
    templates = sorted({r["template"] for r in rest})
    validation_templates = set(templates[::10])  # Split by situation, never by text.

    train, validation, eval_rows = [], [], []
    for record in sources:
        for lang in LANGUAGES:
            report, label = record["reports"][lang], record["labels"][lang]
            key = f"{record['id']}:{lang}"
            if record in held:
                targets = [f for f in label if f in holdout and label[f][0] != "unknown"]
                listed = [*label, *rng.sample([f for f in pool if f not in label], 8)]
                rng.shuffle(listed)
                eval_rows.append(eval_case(key, "heldout_flags", lang, report, label, listed, targets))
                continue
            is_validation = record["template"] in validation_templates
            for variant in range(1 if is_validation else variants):
                if not is_validation and rng.random() < full_rate:
                    chosen = pool  # Production-like: every trainable flag, canonical order.
                else:
                    chosen = choose_flags(rng, label, pool, variant == 0, rng.randint(8, 20))
                renamed = not is_validation and chosen is not pool and rng.random() < rename_rate
                shown = {flag: f"fact_{i:02d}" if renamed else flag for i, flag in enumerate(chosen, 1)}
                row = {"id": f"{key}:{variant}", "template": record["template"], "renamed": renamed,
                       "messages": [{"role": "system", "content": prompt({shown[f]: FLAG_DEFINITIONS[f] for f in chosen})},
                                    {"role": "user", "content": report},
                                    {"role": "assistant", "content": answer(report, label, shown)}]}
                (validation if is_validation else train).append(row)
            if is_validation:
                listed = choose_flags(rng, label, pool, True, 16)
                eval_rows.append(eval_case(key, "validation", lang, report, label, listed, list(label)))
    for case in changed:
        for lang in LANGUAGES:
            eval_rows.append({"id": f"{case['id']}:{lang}", "set": "changed_definitions", "language": lang,
                              "report": case["reports"][lang], "definitions": {case["flag"]: case["definition"]},
                              "expected": {case["flag"]: case["expected"]}, "targets": [case["flag"]]})

    write_jsonl(out / "train.jsonl", train)
    write_jsonl(out / "validation.jsonl", validation)
    for kind in ("validation", "heldout_flags", "changed_definitions"):
        write_jsonl(out / f"eval_{kind}.jsonl", [row for row in eval_rows if row["set"] == kind])
    summary = {"built_utc": datetime.now(timezone.utc).isoformat(), "seed": seed, "source_scenarios": len(sources),
               "train_examples": len(train), "train_renamed": sum(r["renamed"] for r in train),
               "validation_examples": len(validation), "validation_templates": sorted(validation_templates),
               "eval_cases": dict(Counter(r["set"] for r in eval_rows)), "holdout_flags": sorted(holdout),
               "novelty": novelty}
    (out / "build_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def score(case, content):
    """Compare one raw model reply with the expected value of every listed flag."""
    try:
        observations = json.loads(content)
        if not isinstance(observations, list):
            raise ValueError("reply is not a JSON array")
    except ValueError as error:
        return {"error": str(error), "checks": len(case["expected"]), "correct": 0,
                "targets": len(case["targets"]), "targets_correct": 0, "false_positives": 0,
                "misses": 0, "nonverbatim_quotes": 0, "mismatches": []}
    predicted, bad_quotes = {}, 0
    for item in observations:
        if not isinstance(item, dict) or item.get("flag") not in case["expected"] or item.get("value") == "unknown":
            continue
        quote = item.get("evidence")
        bad_quotes += not isinstance(quote, str) or not quote.strip() or quote not in case["report"]
        predicted.setdefault(item["flag"], item.get("value"))
    mismatches = [{"flag": f, "expected": e, "actual": predicted.get(f, "unknown")}
                  for f, e in case["expected"].items() if predicted.get(f, "unknown") != e]
    wrong = {m["flag"] for m in mismatches}
    return {"error": None, "checks": len(case["expected"]), "correct": len(case["expected"]) - len(mismatches),
            "targets": len(case["targets"]), "targets_correct": sum(f not in wrong for f in case["targets"]),
            "false_positives": sum(m["expected"] == "unknown" for m in mismatches),
            "misses": sum(m["expected"] != "unknown" for m in mismatches),
            "nonverbatim_quotes": bad_quotes, "mismatches": mismatches}


def reply_schema(definitions):
    values = sorted({value for flag in definitions for value in allowed(flag)}) if set(definitions) <= set(FLAG_DEFINITIONS) \
        else sorted({v for flag in FLAG_DEFINITIONS for v in allowed(flag)})
    return {"type": "array", "items": {"type": "object", "additionalProperties": False,
            "required": ["evidence", "flag", "value", "said_by_caller"],
            "properties": {"evidence": {"type": "string"}, "flag": {"enum": list(definitions)},
                           "value": {"enum": values}, "said_by_caller": {"type": "boolean"}}}}


def evaluate(model, case_files, output):
    """One attempt per case, no retry or cleanup: measures the raw model, same settings as extract.py."""
    if output.exists():
        raise ValueError(f"{output} exists; choose a new name to keep the previous run")
    cases = [case for path in case_files for case in read_jsonl(path)]
    output.parent.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    by_set = {}
    with output.open("x", encoding="utf-8") as stream:
        for index, case in enumerate(cases, 1):
            payload = {"model": model, "stream": False, "keep_alive": "5m", "think": False,
                       "format": reply_schema(case["definitions"]),
                       "messages": [{"role": "system", "content": prompt(case["definitions"])},
                                    {"role": "user", "content": case["report"]}],
                       "options": {"num_ctx": CONTEXT_TOKENS, "num_predict": 1024, "temperature": 0, "seed": 42}}
            started = time.perf_counter()
            try:
                content = request("POST", "/api/chat", payload)["message"]["content"]
            except (OSError, RuntimeError, KeyError, ValueError) as error:
                content = f"REQUEST FAILED: {error}"
            result = score(case, content)
            row = {"id": case["id"], "set": case["set"], "language": case["language"], **result,
                   "reply": content, "latency_ms": round((time.perf_counter() - started) * 1000)}
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            for bucket in (totals, by_set.setdefault(case["set"], Counter())):
                bucket.update({k: result[k] for k in ("checks", "correct", "targets", "targets_correct",
                                                      "false_positives", "misses", "nonverbatim_quotes")})
                bucket.update(texts=1, texts_all_correct=not result["mismatches"] and not result["error"],
                              errors=result["error"] is not None)
            print(f"{index}/{len(cases)} {case['id']}: {result['correct']}/{result['checks']}"
                  + (f" ERROR {result['error']}" if result["error"] else ""), flush=True)
    summary = {"model": model, "finished_utc": datetime.now(timezone.utc).isoformat(),
               "cases": [str(p) for p in case_files], "total": dict(totals), "by_set": {k: dict(v) for k, v in by_set.items()},
               "note": "Synthetic, provisional; one attempt per case without the app's retry and evidence cleanup."}
    output.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary["by_set"], indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build", help="Validate sources and write fine-tuned/data/")
    b.add_argument("--variants", type=int, default=4, help="Training prompts per text")
    b.add_argument("--seed", type=int, default=13)
    b.add_argument("--allow-near", action="store_true", help="Accept near-duplicate texts found by the novelty check")
    c = commands.add_parser("check", help="Validate one source file (labels, quotes, novelty) without building")
    c.add_argument("file", type=Path)
    e = commands.add_parser("eval", help="Run an Ollama model on evaluation cases")
    e.add_argument("--model", required=True)
    e.add_argument("--cases", type=Path, nargs="+", required=True)
    e.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "build":
        summary = build(variants=args.variants, seed=args.seed, allow_near=args.allow_near)
        print(json.dumps({k: v for k, v in summary.items() if k != "novelty"}, ensure_ascii=False, indent=2))
    elif args.command == "check":
        records = validate_sources(read_jsonl(args.file))
        holdout = set(json.loads((HERE / "holdout.json").read_text(encoding="utf-8"))["flags"])
        novelty = audit_novelty([{"id": r["id"], "reports": r["reports"]} for r in records], ROOT, ROOT / "eval/seen-reports.jsonl")
        flags = Counter(f for r in records for f in r["labels"]["en"])
        print(json.dumps({"valid_scenarios": len(records), "templates": len({r["template"] for r in records}),
                          "with_holdout_flags": sum(any(f in holdout and v != "unknown" for f, (v, _) in r["labels"]["en"].items()) for r in records),
                          "near_duplicates_to_fix": novelty["near_matches_for_review"], "flag_counts": dict(flags.most_common())},
                         ensure_ascii=False, indent=1))
    else:
        evaluate(args.model, args.cases, args.output)


if __name__ == "__main__":
    main()
