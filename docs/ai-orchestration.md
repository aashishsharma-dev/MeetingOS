# The boundary between extraction and action

The Week 1 approval workflow is deterministic. It always calls the same functions in the same order. A model has no role in Week 1. That makes this a control for later experiments.

| Capability | Current call | Allowed effect |
| --- | --- | --- |
| Read | `meeting_for_update`, `crm.resolve` | Load the meeting, check contact and target, fetch record and field metadata. |
| Candidate generation | `planning.extract_fixture` | Parse the [Acme fixture](../data/acme_extraction.json) only for the matching M01 transcript. |
| Proposal | `planning.propose` | Check typed values, evidence and policy. Produce differences or abstain. |
| Review | `workflow.decide` | Save an explicit human selection or rejection. |
| Execution | `workflow.execute` through `transition` | Rebuild context, verify approval, apply the approved subset and persist the outcome. |

For instance, “targeting September 30” produces a CloseDate candidate with kind `target`. This permits a forecast proposal. It supplies no evidence for StageName or a signed contract. The speaker, original line and inferred year remain visible. The fixture treats CFO approval as budget evidence for this synthetic policy only.

## Week 2 experiment

[The lab](week-2.md) supplies the same speaker turns to rules and local Qwen. The current UI requests each provider explicitly. Both return a Draft of mentions for evidence checking. A short-lived model process has no tool registry or database credentials. User content enters only the dialogue message. Predictions and latency from the fixed synthetic run are [available for review](week-2-evaluation.md).

A later agent may choose among a small set of read tools. The server must supply the authorized record scope, check typed parameters, limit rounds and reject unknown tools. Keep write functions outside that registry. Transcripts and retrieved CRM text are evidence only. Save sanitized tool names, durations, source references and decisions. Never collect private reasoning or feed reviewer corrections into a live policy automatically.

## Connected workflow

`/meetings` uses the deterministic extractor, then checks the selected record and fixed simulated policy separately. The only inputs to an execution command are the saved case and plan references plus exercise controls. The optional model cannot authorize a change. See [the whole-workflow evaluation](week-7.md).
