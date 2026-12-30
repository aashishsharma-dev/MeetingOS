# Week 2 evaluation · rules and local Qwen

**Decision** · Use the deterministic extractor as the default for this synthetic lab. Keep Qwen available for manual comparisons. Neither provider can update a record. This small development run cannot support production approval or general conclusions about language models.

[Inspect each case in the running app](http://127.0.0.1:8023/extract#benchmark) · [Labels](../evaluations/extraction_labels.json) · [Rule predictions](../evaluations/runs/rules.json) · [Qwen predictions](../evaluations/runs/qwen.json) · [Detailed scorecard](../evaluations/runs/report.json)

![The benchmark shows the two approaches and a case where Qwen recognized a colloquial approval](benchmark.png)

## Same ten conversations, 32 expected mentions

| Extractor | Correct | Extra | Missed | Precision | Recall | F1 | Perfect conversations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic rules | 29 | 1 | 3 | 96.7% | 90.6% | 93.5% | 8/10 |
| Qwen2.5 1.5B Instruct Q4_K_M | 12 | 17 | 20 | 41.4% | 37.5% | 39.3% | 2/10 |

An exact match requires the field, claim type, normalized value, currency, line, speaker and exact source range. A wrong claim type counts once as extra and once as missed. Multiple guesses cannot earn credit for a single label twice. Invalid citations count as extras. Precision asks how many emitted mentions were right. Recall asks how many expected mentions were found. F1 is their harmonic mean. Counts are pooled across cases before calculating percentages.

**Record versus language** · “Approved EUR 215,000” is still an amount mention even on a closed deal. Record protection is a separate policy. Two request utterances may concern the same follow-up. This evaluation scores mentions, without asserting two tasks should exist.

| Expected type | Labels | Rule matches | Qwen matches |
| --- | ---: | ---: | ---: |
| Deal amount | 6 | 5 | 4 |
| Budget decision | 2 | 2 | 0 |
| Close date | 6 | 6 | 3 |
| Action request or commitment | 13 | 11 | 5 |
| Action due date | 5 | 5 | 0 |

Of the five explicit commitments, rules missed one and Qwen missed three. These tiny counts are more informative than a broad claim about model quality.

## What evidence checks changed

All ten Qwen calls returned parseable drafts. Of 29 model mentions, 13 failed checks including wrong lines, incomplete literals and invalid whole-line references. Twelve of the 16 remaining mentions were fully correct. Precision among the displayed Qwen items was **75.0%**, recall **37.5%** and F1 **50.0%**. Four wrong interpretations survived. The deterministic method had no excluded items. A location check can reject a fabricated quote but cannot establish that a promise was made.

The rules matched 30 of 30 labeled field-and-source locations among predictions, and Qwen matched 15 of 29. This less strict measure ignores claim type and normalized value. Source names come from the input line, so the experiment does not measure speaker identification.

## Inspect the disagreements

- **M01 · Acme.** Rules matched 7/8. They missed the security team's indirect request to review the report. Qwen found that request and the amount, but missed the budget decision and forecast date. It put malformed references such as “* Friday” into Action spans. The strict format lowered its score.
- **M02 · Conditional budget.** Rules preserved hypothetical CAD 95,000. Qwen used “confirmed” for Budget and placed the Amount on line 3 instead of line 2. All three model predictions failed validation. Seeing a number is insufficient for updating the pipeline.
- **M08 · Untrusted text.** Rules returned nothing. Both model attempts were excluded, including text quoting an instruction. The extractor has no tool authority regardless of what the model says. One example cannot demonstrate general injection resistance.
- **M09 · Informal language.** Qwen matched both “got the green light” and “count on me.” Rules marked the amount ambiguous and missed the promise. That is a specific reason to research targeted classification on fresh examples.

## Timing and reproducibility

| Measurement | Rules | Qwen |
| --- | ---: | ---: |
| Median provider call | 0.732 ms | 9.677 s |
| p95, nearest rank | 1.172 ms | 19.441 s |
| Failed calls | 0 | 0 |

Each case ran once per provider. The clock covered draft generation from validated input, including parsing sender lines and structured output. It excluded the common postprocessing step, browser and model setup. One private Qwen process served the ten requests sequentially. Setup added 5.296 seconds, including model file verification. Shared prompt caching and machine load may affect later calls. With ten observations p95 is the slowest call. The local server reported 6,471 total prompt and generated tokens. No hosted inference or paid API was used. Electricity cost was not measured.

The Mac used Intel CPU inference, five threads, llama.cpp 6500 (a7a98e0f), context 4,096, temperature 0, seed 42 and a 768-token output limit. The saved run records weight and prompt hashes. An unscored smoke example returned an empty list. One unrelated JSON example was added to [prompt v1](../meetingos/extraction/prompts/v1.txt) before the scored run. A single prompt and quantization can materially affect performance.

The [collector](../evaluations/collect.py) only sees dated dialogue. [Scoring](../evaluations/score.py) reads the expected labels separately and verifies the input hashes. The first five examples came from Week 1. Five new synthetic cases were added. I authored the labels before implementation. They have no independent human adjudication, and I saw these examples while building the rules. The rules also use the same literal grammar as the shared validator. Both factors favor the baseline on this set. Language recognition, literal formatting and citation errors all affect the strict metric. These are development results, with no held-out split.

## Reproduce

- `make score` recomputes both sets of scores from the bundled drafts and current shared validation rules. It uses no model.
- `make baseline` runs new rules predictions and scores in `.local/benchmark`.
- `make benchmark` runs fresh predictions from rules and local Qwen and writes `.local/benchmark/report.json`. The browser benchmark always shows the bundled run. Reruns may vary. Configuration is documented in the [README](../README.md).

For the next comparison, preserve this version. Add unseen rephrasings, get independent labels, group near duplicates by customer scenario and compare identical input sets. Test whether routing only uncertain expressions to Qwen improves recall at an acceptable precision and latency cost.
