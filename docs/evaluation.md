# Development evaluation

**Week 8** · [Final results, timing and limits](week-8.md). The release reran the workflow and rescored the original extraction predictions. The tests preserve W18 as a known miss. No new model inference or held-out evaluation was performed.

**Week 7** · [Full workflow results](week-7.md#5--score-the-full-workflow) use 20 new synthetic cases, a scripted seller and fresh databases. Run `make evaluate-workflow`. The evaluation inspects every Opportunity and Task after the run. One missed amount explains the gap between 19 exact outcomes and 20 cases.

## Week 1 · Policy checks

**Week 2** · See [the measured transcript evaluation](week-2-evaluation.md) for rules versus local Qwen. The following Week 1 policy tests remain separate.

**Question** · Given structured candidate facts and a known CRM state, does the workflow propose, withhold, block or execute the right thing?

Run `make evaluate`. The [ten labels](../evaluations/development.json) were prepared separately from implementation using the synthetic customer scenarios and expected policy. No external human adjudication has taken place. The [test harness](../tests/test_development.py) passes a meeting ID and scenario to the driver. Expected values, outcomes and evidence enter only the comparison. No application module loads a label.

| ID | Scenario | Expected behavior |
| --- | --- | --- |
| D01 | Revised Acme terms | Propose amount, forecast date and confirmed budget with lines 1, 2 and 1. |
| D02 | Conditional Canadian pilot | Withhold a hypothetical amount. |
| D03 | Two plausible rollouts | Stop before selecting either opportunity. |
| D04 | Signed deal | Block a change to Closed Won. |
| D05 | Conflicting onboarding dates | Withhold both dates. |
| D06 | Amount permission removed | Keep date and budget only. |
| D07 | Extracted EUR against USD | Keep date and budget only. |
| D08 | Acme names, different accounts | Block the contact mismatch. |
| D09 | Completed meeting replay | Reuse one review, one receipt and version 2. |
| D10 | Changed version after approval | Preserve the newer amount with zero receipts. |

## Measurement

All ten development expectations passed on each database during this session. They were part of the original 46 automated tests, so counts overlap. Additional tests cover malformed evidence, speaker mismatch, negative and invalid values, a stale snapshot, forbidden fields, rejection, failed audit rollback and concurrent retries.

These are known regression inputs. M01 uses prerecorded structured candidates. The other cases exercise rules using constructed inputs or database changes. D05 does not test task creation. No accuracy, inference latency, productivity or ROI claim follows from passing these checks. A genuine failure can still occur when mapping language to candidates, e.g. missing a negation or attaching a date to the wrong obligation.

## Next experiment

1. Separate transcript-only inputs from adjudicated labels for exact target, field, typed value, modality and evidence span. Add speaker, currency, malicious instructions, missing data, duplicates, missing commitments, tasks and partial failures.
2. Freeze a rules baseline, a local model configuration and a hybrid proposal policy. Score raw candidates separately from validated actions. Never give an extractor evaluation labels, approval commands or execution access.
3. For fields and tasks, report correct predictions divided by total predictions for precision and by all labeled positives for recall. Report abstentions, unsupported proposals, citation matches, unauthorized attempts blocked, duplicate actions, reviewer corrections, execution failures and p50/p95 latency with denominators. Mark empty denominators unavailable.
4. Grow toward at least 50 cases, grouping near duplicates by meeting family before splitting. Reserve an independently reviewed unseen split. Investigate misses before changing prompts and rerun the development set. Report results even when simple rules win.
