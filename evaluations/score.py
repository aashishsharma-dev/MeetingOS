"""Score saved, transcript-only runs. A failed call cannot earn a perfect empty case."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median

from meetingos import ROOT
from meetingos.extraction.contracts import Draft, Finding, Transcript, examples
from meetingos.extraction.pipeline import validate

from .collect import input_hash

FIELDS = ["Amount", "Budget", "CloseDate", "Action", "DueDate"]


def percent(numerator: int, denominator: int) -> float | None:
    return round(100 * numerator / denominator, 2) if denominator else None


def metrics(tp: int, fp: int, fn: int) -> dict:
    return {
        "correct": tp,
        "extra": fp,
        "missed": fn,
        "precision": percent(tp, tp + fp),
        "recall": percent(tp, tp + fn),
        "f1": percent(2 * tp, 2 * tp + fp + fn),
    }


def reference(transcript: Transcript, labels: list) -> list[dict]:
    by_line = {s.line: s for s in transcript.turns}
    expected = []
    for line, field, kind, span, value, currency in labels:
        utterance = by_line[line]
        literal = utterance.text if span == "*" else span
        if utterance.text.count(literal) != 1:
            raise ValueError("A gold span must occur exactly once in its source turn.")
        start = utterance.text.index(literal)
        finding = Finding(
            field=field,
            kind=kind,
            line=line,
            speaker=utterance.speaker,
            span=literal,
            excerpt=utterance.text,
            start=start,
            end=start + len(literal),
            value=utterance.text if value == "*" else value,
            currency=currency,
        )
        expected.append(finding.model_dump(exclude={"caution", "excerpt"}))
    return expected


def key(item: dict) -> str:
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def location(item: dict) -> tuple:
    return tuple(item[k] for k in ("field", "line", "speaker", "start", "end", "span"))


def score_case(method, transcript, labels, entry):
    if entry["input_sha256"] != input_hash(transcript):
        raise ValueError("Input has changed since collection. Recollect both providers.")
    gold = reference(transcript, labels)
    error = entry.get("error")
    draft = Draft(items=[]) if error else Draft.model_validate(entry["draft"])
    view = validate(transcript, method, draft, entry["elapsed_ms"], entry.get("tokens"))
    actual = [f.model_dump(exclude={"caution", "excerpt"}) for f in view.items]
    left = {key(f): f for f in gold}
    if len(left) != len(gold):
        raise ValueError("Duplicate gold label")
    hits = []
    extras = []
    for item in actual:
        if key(item) in left:
            hits.append(left.pop(key(item)))
        else:
            extras.append(item)
    rejects = [
        {
            "field": r.item.field,
            "line": r.item.line,
            "kind": r.item.kind,
            "span": r.item.span,
            "reason": r.reason,
        }
        for r in view.rejected
    ]
    matched = Counter(map(location, gold)) & Counter(map(location, actual))
    return {
        **metrics(len(hits), len(extras) + len(rejects), len(left)),
        "elapsed_ms": entry["elapsed_ms"],
        "tokens": entry.get("tokens"),
        "error": error,
        "citation_hits": sum(matched.values()),
        "perfect": not (error or extras or rejects or left),
        "hits": hits,
        "unexpected": extras,
        "missing": list(left.values()),
        "rejected": rejects,
    }


def aggregate(rows: list[dict]) -> dict:
    latency = sorted(r["elapsed_ms"] for r in rows if not r["error"])
    tp, fp, fn = (sum(row[k] for row in rows) for k in ("correct", "extra", "missed"))
    counts = {
        k: Counter(item["field"] for r in rows for item in r[k])
        for k in ["hits", "unexpected", "missing", "rejected"]
    }
    supported = sum(r["citation_hits"] for r in rows)
    field_metrics = {
        f: metrics(
            counts["hits"][f], counts["unexpected"][f] + counts["rejected"][f], counts["missing"][f]
        )
        for f in FIELDS
    }
    commitments = [
        item
        for row in rows
        for item in row["hits"] + row["missing"]
        if item["field"] == "Action" and item["kind"] == "commitment"
    ]
    missed = sum(
        item["field"] == "Action" and item["kind"] == "commitment"
        for row in rows
        for item in row["missing"]
    )
    tokens = [r["tokens"] for r in rows if r["tokens"] is not None]
    return {
        **metrics(tp, fp, fn),
        "after_validation": metrics(tp, fp - sum(len(r["rejected"]) for r in rows), fn),
        "by_field": field_metrics,
        "cases": len(rows),
        "exact_cases": sum(r["perfect"] for r in rows),
        "failed_calls": len(rows) - len(latency),
        "empty_outputs": sum(not r["error"] and not (r["correct"] + r["extra"]) for r in rows),
        "rejected": sum(len(r["rejected"]) for r in rows),
        "citation_hits": supported,
        "citation_precision": percent(supported, tp + fp),
        "missed_commitments": missed,
        "total_commitments": len(commitments),
        "tokens": sum(tokens) if tokens else None,
        "median_ms": round(median(latency), 4) if latency else None,
        "p95_ms": latency[math.ceil(len(latency) * 0.95) - 1] if latency else None,
    }


def score(folder: Path, methods: list[str]) -> dict:
    samples = {s.id: s.transcript for s in examples()}
    runs = {m: json.loads((folder / f"{m}.json").read_text()) for m in methods}
    labels = json.loads((ROOT / "evaluations/extraction_labels.json").read_text())["cases"]
    if samples.keys() != labels.keys() or any(
        r["cases"].keys() != labels.keys() for r in runs.values()
    ):
        raise ValueError("All inputs, labels and predictions must cover identical case IDs.")
    report = {"count": len(labels), "targets": sum(map(len, labels.values())), "methods": {}}
    for method, run in runs.items():
        if run["metadata"]["method"] != method:
            raise ValueError("Wrong method in saved run.")
        rows = {
            sid: score_case(method, source, labels[sid], run["cases"][sid])
            for sid, source in samples.items()
        }
        report["methods"][method] = {
            "metadata": run["metadata"],
            "summary": aggregate(list(rows.values())),
            "cases": rows,
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=ROOT / "evaluations/runs")
    parser.add_argument("--rules-only", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    report = score(args.runs, ["rules"] if args.rules_only else ["rules", "qwen"])
    for method, section in report["methods"].items():
        print(method, json.dumps(section["summary"], indent=2))
    if args.save:
        output = args.runs / ("rules-report.json" if args.rules_only else "report.json")
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
