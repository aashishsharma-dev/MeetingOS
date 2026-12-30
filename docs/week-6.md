# Week 6 · Did Salesforce save it?

[Open Seller review](http://127.0.0.1:8023/seller) · [Trace the code](../meetingos/execution.py) · [Inspect the recovery tests](../tests/test_execution.py) · [See the sequence](diagrams/execution.png)

A seller at fictional Meridian Systems approves a forecast change for Northbank Foods. A few seconds after clicking Apply, the connection drops. If we send everything again, Sales Ops might get two tasks. If we mark it complete, the forecast may still be wrong.

**A timeout means the caller lacks a confirmed outcome.** The update could have committed. Our job is to preserve the seller’s intent, find out what happened and keep a delayed request from doing harm.

This week adds controlled execution to the existing review, with a local receiver that simulates Salesforce. All data is synthetic. The dropdown injects failures immediately. No API calls, customer messages, background jobs or real network delays are involved in the simulation.

## 1 · Choose exactly what to apply

Open [Seller review](http://127.0.0.1:8023/seller) and refresh any tab left open from Week 5. Start with a fresh R01. To practice without touching your saved workspace, run `make execute-demo` in the project directory at any time.

1. Check **Retail Portal Rollout**, O06, order NB-1078. The customer has another open deal. R01 has a verified link and order reference. M03 remains a separate matching exercise.
2. Read Theo’s confirmation and the forecast rule. Select **Close date → Approve**. September 15, 2027 is still in CRM. The seller approved a proposal for October 1.
3. Leave Amount and Budget pending. Tick **Also approve one task** to verify the signing timeline by June 29. This is an optional internal reminder seven days after the June 22 meeting, a teaching assumption. It is separate from the customer’s commitments. The checkbox plus the Apply click authorizes this specific task. No email is sent.

![Current and proposed dates, seller approval and optional follow-up](execution.png)

[The plan builder](../meetingos/execution.py) collects every currently approved, supported field. If two fields are approved, both appear in the summary. Reject, question or edit one before executing if the scope is wrong. The browser sends the ID of the exact combination shown. It cannot submit a new amount, another record, a task body or a claimed identity.

**Try a change of mind.** Before executing, use **Edit → Use simulated reply**, explain the correction and save. The October 1 plan expires. October 8 needs renewed approval. The following walkthrough assumes the original October 1 approval.

## 2 · Keep identity separate from freshness

Think of a Salesforce approval linked to a particular record snapshot. Four identifiers answer four different support questions.

| Question | Example | What changes it? |
| --- | --- | --- |
| Which CRM snapshot was reviewed? | O06 version 1 | A CRM update advances the mock version. |
| What did the seller approve? | CloseDate revision 1 | Editing and approving again produces a later revision. |
| Which business action are we delivering? | One operation ID | The server fingerprints the reviewer, case, target, version, approved changes, tokens and optional task. A changed plan gets a new ID. |
| Which delivery are we checking? | Attempt 1 | A permitted retry increments the attempt under the same operation ID. |

A receipt is separate proof from the receiving system. An operation ID can exist before anything was saved. A record version can advance because someone else edited the deal. Seeing October 1 on screen cannot prove that our task was created.

## 3 · Follow a single successful write

Read [execution.py](../meetingos/execution.py) in this order. Each numbered step owns a short transaction.

1. **`prepare()` records intent.** Rebuild the current plan under lock. Save its ID, approved values, attempt and history before delivery. A repeated request finds the same row. An unfinished operation pauses further decisions on this case. A crash here leaves an operation we can investigate.
2. **`receive()` applies the plan.** Lock and recheck the active attempt, target, policy, evidence, seller decisions, permissions and original values. [The conditional update](../meetingos/crm.py) requires the expected version and old field values in the update itself. If another writer wins, stop. Update the Opportunity, optionally insert the Task, and create the unique destination receipt in one transaction. A task failure rolls the whole transaction back.
3. **`reconcile()` verifies the result.** Match the receiver’s proof to the operation. Persist the receipt locally and report **Saved once**. A replay reads the recorded result.

The task uses the stable key `FOLLOW-R01-O06`. An existing key or an equivalent open subject on O06 suppresses the option. Subject matching is a heuristic. Two sellers can use different wording, or legitimately need similar tasks. For a pilot, agree on a business key such as org, source meeting, target and follow-up type.

```mermaid
sequenceDiagram
    participant S as Seller
    participant J as MeetingOS
    participant R as Mock CRM
    S->>J: Apply approved plan
    J->>J: Save ID and attempt as unknown
    alt Timeout after save
        J->>R: Deliver with same ID
        R->>R: Commit changes, task and proof
        R--xJ: Reply lost
    else Timeout before delivery
        J--xR: Request lost
    end
    J-->>S: Outcome unknown
    S->>J: Check outcome
    J->>R: Find proof under lock
    alt Committed
        R-->>J: Original receipt
        J-->>S: Saved once
    else No commit and old attempt disabled
        R-->>J: Safe to retry
        J-->>S: Offer explicit retry
    end
```

## 4 · Rehearse three failures in one run

Before each click, predict the Opportunity version and number of new tasks. Use **Delivery scenario** above the Apply button. This order lets you practice all three failures on the same plan.

| Your action | What the seller learns | Actual state after checking |
| --- | --- | --- |
| Choose **Timeout before delivery** and **Apply to mock CRM**. Reload, then **Check outcome**. | The request is initially unknown. Under lock, the mock finds no receipt and disables attempt 1. | Retry available. O06 v1, zero new tasks. |
| Keep the task selected. Choose **Task fails during save** and **Retry same operation**. | The date update ran inside the transaction. Task creation failed, rolling both back. | Known failure. O06 v1, zero new tasks. |
| Choose **Timeout after save** and **Retry same operation**. | The response was lost. The app pauses further actions. | The destination already holds O06 v2 and one task. The caller still needs proof. |
| Select **Check outcome**, then **Replay same request**. Open **Execution history**. | The same receipt appears. Compare the operation ID and attempt numbers. | O06 v2, one task, one receipt. Amount stays USD 126,000 and Budget remains No. |

**Replay** asks for the existing result. **Retry** explicitly authorizes another delivery of the same plan after the earlier attempt is known safe to retry. The distinction matters when two browser tabs are open.

**Why the negative result is safe here.** Delivery and reconciliation share a database lock. If delivery finishes first, the checker sees its receipt. If the checker wins, it closes that attempt while holding the lock. A late delivery must see the same active attempt number to proceed. A check for attempt 1 cannot cancel attempt 2. In a distributed integration a missing receipt alone cannot rule out an in-flight request.

## 5 · Design for a company

Start by asking an account executive and RevOps to show the last forecast correction they had to undo. Identify the actual final milestone, who owns Close Date, which automations fire and what the seller would do during an outage. If the existing Salesforce process already handles that well, measure the case for a change first.

| Decision | Practical implementation and trade-off |
| --- | --- |
| Data and authority | Ask the meeting platform owner for stable meeting and revision IDs, permitted transcript access and delivery times. Ask RevOps to validate the order link, forecast policy and review window. Missing identity or stale evidence keeps the case in manual review. |
| Effective permissions | The Salesforce admin should verify Opportunity sharing, field update access and Task create access for the acting user. The mock has simple flags. If using Apex, explicitly test each permission boundary with restricted users. [Salesforce Apex security](https://developer.salesforce.com/docs/platform/lwc/guide/apex-security.html) |
| Conditional writes | For a supported single-record REST update, evaluate `If-Unmodified-Since` and test its timestamp behavior in the target org. On a 412 response, reload and ask for fresh approval. A conditional write protects against stale data. It cannot identify a lost response. [sObject Rows](https://developer.salesforce.com/docs/platform/api-rest/guide/resources-sobject-retrieve-patch.html) · [HTTP status codes](https://developer.salesforce.com/docs/platform/api-rest/guide/errorcodes.html) |
| Duplicate effects | For this multi-record use case, consider a narrow Apex endpoint that claims a unique org-scoped operation ID, checks the approved payload, updates the deal, creates the task and records the result in one transaction. A repeated ID with a different payload must be rejected. Return the original result to an authorized caller for an exact replay. This adds customization and support responsibility. [Salesforce integration patterns](https://developer.salesforce.com/docs/atlas.en-us.integration_patterns_and_practices.meta/integ/integ_pat_selection_guide.htm) |
| Simpler alternative | Evaluate Composite with `allOrNone` for related writes. Inspect every subresponse. Atomic rollback covers a failed bundle. Duplicate delivery and lost responses still need a durable identity and outcome check. Inventory downstream Flows and external notifications separately. [Composite requests](https://developer.salesforce.com/docs/platform/api-rest/guide/resources-composite-composite-post.html) |
| Availability | Set finite connection and response deadlines from measured latency. On timeout, record unknown and query by operation ID. Retry safe lookups with bounded, increasing delays and random variation. Monitor API consumption. Resend a write only when safely deduplicated or the prior attempt is definitively closed and approvals are current. [Salesforce API usage](https://developer.salesforce.com/blogs/2024/11/api-limits-and-monitoring-your-api-usage) |

**Who owns an unknown outcome?** Integration support receives the operation ID, attempt, time, org and record ID. Keep sensitive meeting text out of logs. If Salesforce cannot confirm the result, hold the action, prevent another submission and involve the Salesforce admin. RevOps verifies the actual record, Task and downstream effects before any corrective action. A correction needs its own review. Never overwrite a subsequent seller edit to undo an earlier action.

**Pilot before rollout.** In an authorized setting, observe the manual workflow, then run read-only comparisons. Rehearse dropped responses and revoked permissions with synthetic sandbox records. Offer one field to a small seller group inside their existing workflow. Keep the task disabled until tested separately. Compare the fraction of all eligible meetings with a correct saved update, median seller effort including rework, duplicate effects and age of unresolved operations against the manual baseline. Agree on a support deadline before enabling writes. Pause writes on any unauthorized or duplicate effect, or when unresolved actions exceed the agreed support limit. Keep manual work available for unaffected deals. [Company pilot worksheet](company-pilot.md)

## 6 · Verify and explain it independently

```bash
make execute-demo
.venv/bin/python -m pytest -q tests/test_execution.py tests/test_api.py
```

The demo runs entirely in memory. Expect one operation, three attempts, versions 1 → 1 → 2 after each attempt, and one final task. The receipt varies on a fresh run. For a fresh browser rehearsal, stop your local server and use a new workspace name such as `MEETINGOS_WORKSPACE=week6practice make run`. Keep your earlier database.

**What we removed.** The original review reloaded the same CRM records for each possible correction, then repeated the review after saving. Now one transaction shares the locked records and reuses the inserted event. A fresh local SQLite review fell from 32 to 6 SELECT statements and a first date approval from 55 to 8, including the execution checks. These are query counts, with no latency or adoption claim. New requests still reread current permissions and values. The duplicate context panel is gone, the draft appears only for open questions, and execution uses the same page. No new package or worker was needed.

**Exercise.** Open [the late-delivery test](../tests/test_execution.py). Find the call to `receive()` using attempt 1 after attempt 2 starts. Predict what would happen if delivery checked only the operation ID. Then run `.venv/bin/python -m pytest -v -k fences_late_attempt`. Which check prevents the delayed write?


**Next week** · Evaluate complete outcomes, including correct abstentions, incorrect targets, duplicate effects, failures and time spent recovering. Keep extraction quality and execution safety as separate measurements.
