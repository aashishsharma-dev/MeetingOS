# Week 7 · One meeting from transcript to receipt

[Start a meeting](http://127.0.0.1:8023/meetings) · [See the flow](diagrams/workflow.png) · [Read the evaluation](../evaluations/workflow.py) · [Inspect the tests](../tests/test_intake.py)

**Goal** · Follow a new synthetic conversation through evidence extraction, an explicit deal choice, field decisions and a Salesforce-style update. Be able to prove which record changed, what stayed untouched and how many times the update ran.

Until Week 6 the transcript lab, the matching exercise and the seller demo used different examples. This week one saved meeting ID connects them through the same underlying services. The saved path uses deterministic extraction and a local mock CRM. Qwen remains available for read-only comparison. No credentials, real Salesforce calls or outgoing messages are involved.

## 1 · Save the conversation once

Open [Meetings](http://127.0.0.1:8023/meetings). The editable Toronto example is ready. Choose **Clear form** for your own synthetic dialogue. Pick an existing fictional contact from the email suggestions. Use the exact customer name as the speaker. Unknown contacts stop at matching.

![Editable Toronto transcript and saved meeting list](meetings.png)

| Input | Practice value |
| --- | --- |
| Customer email | sofia.chen@acmelogistics.example |
| Meeting date | July 16, 2027 |
| Time zone | America/Toronto |
| Title | Toronto dispatch pilot |

```text
Sofia Chen: Legal confirmed November 12, 2027 for signing the pilot contract.
Sofia Chen: Finance approved the contract value of CAD 74,000.
Sofia Chen: Finance approved the budget.
```

Choose **Save & find opportunity**. [Intake](../meetingos/intake.py) validates the transcript using the Week 2 contract, stores normalized turns and creates a stable ID from the local actor, contact email, date, zone and turns. Empty lines are removed and citations use the saved turn numbers. The first title is retained. A renamed duplicate opens the same evidence and decisions. A database uniqueness constraint also protects simultaneous submissions.

Think of that key as a local stand-in for a source meeting ID. Identical conversations on the same day can collide under this convention. A real integration needs the source system, organization, event ID and transcript revision. A changed upload here starts a separate case. It does not automatically invalidate an older case.

## 2 · Verify which deal the conversation belongs to

The extractor identifies claims. The matching service separately resolves Sofia’s email, account and eligible opportunities. Review the quote and click **Confirm O03** for Toronto Dispatch Pilot. This creates an audited match event. The original conversation remains unchanged. A sole eligible deal still needs a seller check because the input lacks a trusted calendar link.

For the harder case, choose **Meetings → Northbank rollout**. For the exercise, assume the customer independently confirmed order **NB-1078**. Enter this reference. Try **Confirm O05** first, then **Confirm O06**. O05 belongs to NB-1042 and must be refused. The API checks the selected ID, the current candidates and the unique order match. Without the reference, leave the meeting open.

The seller supplies this evidence in the simulation. The application cannot prove that a separate confirmation actually took place. A real pilot would need an authoritative order source, a reference to the confirmation and an accountable user.

## 3 · Compare evidence with the current record

Return to Toronto in **Saved meetings**. The existing Seller review now reads your saved case. The table assumes a fresh workspace.

| Field | Current | Proposed | Decision to practice |
| --- | --- | --- | --- |
| Close Date | August 20, 2027 | November 12, 2027 | Approve |
| Amount | CAD 68,000 | CAD 74,000 | Reject with a reason |
| Budget confirmed | No | Yes | Leave pending |

Read the highlighted quote. The simulated policy treats final signing as forecast close and assumes other conditions are clear. A pending purchase order, conflicting dates or unsupported wording can still block the proposal. This example crosses a calendar quarter. Check what the company actually forecasts before adopting that policy.

[Seller review](../meetingos/seller.py) runs the [same field rules](../meetingos/recommendations.py) as the preview. The browser cannot pass a forecast assumption to the write path. An edit without matching evidence stays unsupported. Scripted correction replies remain exclusive to R01. The original transcript can be expanded without leaving review.

## 4 · Apply and verify

1. Select **Close date → Approve**. Verify that only Close date appears in the execution plan. Approval leaves O03 unchanged.
2. Optionally select **Also approve one task**. It is an internal reminder seven days after the meeting. For this walkthrough leave it off.
3. Choose **Timeout after save → Apply to mock CRM**. The app reports an unknown outcome. Reload, or open the meeting again from the saved list.
4. Choose **Check outcome**. Expect one receipt, O03 v1 → v2, and the November 12 date. Amount stays CAD 68,000. Budget stays No.
5. Choose **Replay same request**. Verify the receipt ID. Submit the original transcript again with a different title and reopen the same saved result.

[Execution](../meetingos/execution.py) recomputes the exact approved plan under lock, including active permissions, record values, evidence and revisions. One unresolved write pauses other writes to that Opportunity. The mock commits the change, optional task and proof together. Reusing a prior operation returns its existing state. An applied field is consumed for that meeting, so it cannot later reverse a newer meeting’s update. A previously unexecuted approval still needs fresh review if the CRM changes.

```mermaid
flowchart TD
    A["New synthetic transcript"] --> B["Save once and extract claims"]
    B --> C{"Eligible deal and seller confirmation?"}
    C -->|Missing or ambiguous| D["Pause for verification"]
    C -->|Yes| E["Compare evidence, current values and policy"]
    E --> F{"Any supported changes?"}
    F -->|No| G["Explain why CRM stays unchanged"]
    F -->|Yes| H["Seller decides each field"]
    H -->|Apply approved plan| I{"Recheck access, version and values"}
    I -->|Changed| J["Refresh and review again"]
    I -->|Current| K["Attempt update and proof together"]
    K -->|Timeout| L["Check outcome by operation ID"]
    K -->|Acknowledged| M["Show receipt"]
    L -->|Proof found| M
    L -->|Prior attempt disabled| N["Offer explicit retry"]
```

## 5 · Score the full workflow

From the project directory, run the following. The evaluation creates a fresh temporary SQLite database per scenario and leaves your saved meetings alone.

```bash
make evaluate-workflow
.venv/bin/python -m pytest -q tests/test_intake.py tests/test_api.py
```

[Inputs and scripted seller actions](../evaluations/workflow_inputs.json) are separate from [expected outcomes](../evaluations/workflow_labels.json). The script acts on the field names it was instructed to approve only when the system offers them. It cannot inject a missing proposal. The scorer compares the target, exact proposed fields and values, final state, every Opportunity row, existing and new tasks, receiver proof and receipt replay. The timeout cases reopen storage before checking. Separate browser and API tests exercise the interface.

| Question | Measured result | Meaning |
| --- | --- | --- |
| Was the entire result correct? | **19 / 20** | Every scored check must match for a case to pass. |
| Were all expected updates saved correctly? | **5 / 6** | One valid amount was missed. |
| Did cases requiring no MeetingOS write avoid changes? | **14 / 14** | Includes blocked matching, uncertainty, unchanged values, rejection, stale data and rollback. The external edit in W15 survived. |
| Did completed writes replay safely? | **5 / 5** | Five receiver proofs, two new tasks and no duplicate effects. |
| Did the two simulated timeouts recover? | **2 / 2** | One original receipt recovered and one explicitly retried write. |

These are overlapping measures of 20 synthetic development scenarios. They do not measure autonomous matching, adoption or production safety. The test suite separately checks programmed invariants. It permits the documented W18 abstention while the outcome scorer counts it as a miss.

**Why one failed.** In W18 Sofia said “The total contract value is now CAD 72,500 and Finance has formally approved it.” The extractor found the amount. The policy could not connect the later approval to that exact contract value, so the system withheld the change. The expected business outcome was an approved update. One missed proposal explains the absent write, receipt and replay. Count it once. Before broadening the rule, add unseen examples with two amounts, tax, monthly fees, negations and other uses of “it”.

**Why the labels matter.** The first run flagged W17 as well. Its label expected a Budget update even though O09 already had Budget confirmed set to Yes. Comparing the original CRM row justified correcting the label. Only Amount needed changing. The scenario inputs and labels have not had independent review.

**Different question from Week 2.** [The extraction benchmark](week-2-evaluation.md) measured exact mentions across ten different conversations. Rescoring the frozen outputs gives 29 of 32 correct mentions for rules and 12 of 32 for Qwen. The 19 of 20 result belongs to the rules-based meeting workflow with scripted decisions. It cannot be compared directly with extraction F1. No model was given write access.

## 6 · Keep the workflow small

- One save runs parsing, extraction and matching. The seller no longer needs to copy claims between labs or configure a separate preview.
- The existing meeting, match, decision, operation and receipt tables serve the new workflow. No new database migration, background worker, package, dashboard or model call.
- CRM data is reused inside each transaction. Read current context again before a decision or delivery. Removing that read would allow stale approvals.
- Keep the two human decisions separate. Confirming the deal answers “where?” Approving a change answers “what?” Execution produces proof of what actually happened.

**Five-minute exercise** · Change the Toronto amount to USD 74,000 in a fresh transcript and confirm O03. Predict which fields will remain eligible. Explain why the system should still allow independent decisions about the date and budget. Then inspect W10 and W18. One withheld amount is correct and the other is a miss.

**Enterprise checkpoint** · Ask RevOps for the actual forecasting milestone, the integration team for stable event and order identifiers, and sales representatives for their usual review location. Start in read-only shadow mode with authorized data. Independently label a fresh sample including missing transcripts and unresolved deals. Measure correct saved updates per eligible meeting, wrong-record writes, rework minutes and the age of uncertain outcomes. Pause on an unauthorized or duplicate effect. [Pilot planning exercise](company-pilot.md)


**Week 8** · [Review the release and explain the miss](week-8.md).
