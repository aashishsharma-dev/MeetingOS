"""Collect one prediction per synthetic transcript before looking at reference labels."""

import argparse
import hashlib
import json
import subprocess
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from meetingos import ROOT
from meetingos.extraction import qwen
from meetingos.extraction.contracts import Transcript, examples

RUNS = ROOT / "evaluations/runs"


def digest(source: str) -> str:
    return hashlib.sha256(source.encode()).hexdigest()


def input_hash(transcript: Transcript) -> str:
    return digest(transcript.model_dump_json())


def collect(method: str, folder: Path) -> None:
    samples = examples()
    metadata = {"method": method, "generated_utc": datetime.now(UTC).isoformat(timespec="seconds")}
    if method == "qwen":
        server, _ = qwen.locations()
        if not qwen.available():
            raise SystemExit("Configure the local model first. See README.")
        version = subprocess.run(
            [server, "--version"], capture_output=True, text=True, env={}, timeout=10, check=True
        )
        metadata.update(
            model=qwen.MODEL,
            model_sha256=qwen.WEIGHTS_SHA,
            runtime=(version.stdout + version.stderr).splitlines()[0],
            prompt="v1",
            prompt_sha256=digest(qwen.PROMPT),
            parameters=qwen.CONFIG,
            threads=5,
            context=4096,
            backend="CPU",
        )
        context = qwen.session()
    else:
        from meetingos.extraction.rules import extract

        context = nullcontext(extract)
        metadata.update(version="rules-v1")
    results = {}
    before = perf_counter()
    with context as provider:
        metadata["setup_ms"] = round(1000 * (perf_counter() - before), 3)
        for sample in samples:
            entry = {"input_sha256": input_hash(sample.transcript)}
            start = perf_counter()
            try:
                draft, tokens = provider(sample.transcript)
                elapsed = perf_counter() - start
                entry.update(draft=draft.model_dump(), tokens=tokens)
            except qwen.LocalError as exc:
                elapsed = perf_counter() - start
                entry.update(error=str(exc))
            entry["elapsed_ms"] = round(1000 * elapsed, 4)
            results[sample.id] = entry
            print(
                method, sample.id, entry["elapsed_ms"], "ms", entry.get("error", "ok"), flush=True
            )
    folder.mkdir(exist_ok=True, parents=True)
    dest = folder / f"{method}.json"
    dest.write_text(
        json.dumps({"metadata": metadata, "cases": results}, ensure_ascii=False, indent=2) + "\n"
    )
    if any("error" in r for r in results.values()):
        print("Failures recorded. Score the entire set, including failed calls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=["qwen", "rules"])
    parser.add_argument("--output", type=Path, default=ROOT / ".local/benchmark")
    args = parser.parse_args()
    collect(args.method, args.output)
