# From seller review to a company pilot

[Test where sellers would review](week-10.md) · [Open the pilot lab](http://127.0.0.1:8023/pilot) · [Review the synthetic case](week-5.md) · [See the value model](business-impact.md)

**The decision to earn** · Would one sales team finish its post-call work faster, at equal or better accuracy, with this workflow? Make a separate decision about whether to authorize any writes.

**Current recommendation** · Continue with synthetic workflow testing. The local app demonstrates review behavior. It gives no evidence of company data coverage, live identity and permissions, actual seller time, adoption or business impact. A production deployment decision would be premature.

## A proposed Salesforce implementation

**Ask for discovery first.** Take one sales team and one decision, the expected Close Date after a commercial review. Ask the manager to show one slipped forecast and one correct update. A useful finding could be that an existing validation rule, missing order data or a delayed handoff explains the delay. If a clearer process or a Salesforce screen change solves it, compare that option before funding a transcript integration.

### What would change at the company boundary

```mermaid
flowchart LR
    M[Approved meeting source] --> F[Check access and final revision]
    F --> E[Extract claims with line references]
    S[Salesforce in seller context] --> P[Check target and forecast policy]
    E --> P
    P -->|uncertain| H[Manual review]
    P -->|eligible| L[Opportunity screen action]
    L -->|pilot| R[Read-only comparison and feedback]
    L -. separate write authorization .-> W[Revalidate approved operation]
    W --> T[Destination transaction and receipt]
    T -->|lost response| C[Reconcile by operation ID]
```

**1. Get the data contract signed off.** Ask the platform owner for a synthetic example of a finalized event, a correction and a deletion. Require org ID, meeting ID, revision, organizer, permission for the intended use, completion time and an authorized reference to the source. Deduplicate on org, source and revision. Count late or missing transcripts against calendar inventory. A correction supersedes pending evidence and cancels its approvals. Model access to CRM and to the transcript separately. If either check fails, suppress the evidence and leave the seller in the standard workflow.

**2. Bring review into the seller’s existing screen.** In an authorized sandbox, prototype a desktop Lightning screen quick action on Opportunity. Use the record ID as a candidate. Verify it against the contact role, account, open status and approved order reference. Show old date, proposed date, exact quote and one reason for uncertainty. In a read-only trial, capture accept, correct, decline or skip and let sellers finish in their normal workflow. Count the extra work. [Salesforce record quick actions](https://developer.salesforce.com/docs/platform/lwc/guide/use-quick-actions.html)

**3. Demonstrate a denial.** Use two sandbox identities with different permissions. Prefer Lightning Data Service for supported record access. With Apex, enforce sharing and explicitly enforce object and field permissions, for example with user-mode queries and writes. Test read denial, lost edit access and a record reassigned after review. The source platform may still forbid showing a quote to a seller who can see the opportunity. [Salesforce guidance on secure Apex](https://developer.salesforce.com/docs/platform/lwc/guide/apex-security.html)

**4. Separate conflicting edits from duplicate delivery.** For a future single-record save, the UI API supports a conditional update with `ifUnmodifiedSince` and the original `LastModifiedDate`. On conflict, refresh the record and require a new review. This check cannot tell you whether an earlier request saved the record. [Salesforce updateRecord](https://developer.salesforce.com/docs/platform/lwc/guide/reference-update-record.html)

**5. Obtain proof before enabling automatic retries.** One design for an approved write phase is a narrow Apex command. Validate a server-held approval bound to org, user, source revision, target, old and new values, policy and operation ID. Reauthorize the caller. Serialize competing requests, enforce a unique operation key, compare the stored payload fingerprint on replay and lock the target for a fresh check. Commit the permitted update and receipt together or roll back both. Return existing proof only to an authorized caller. A changed payload under the same key is a conflict. Account separately for effects from Flow, outbound notifications and downstream integrations. Start with tasks disabled. [Salesforce integration patterns](https://developer.salesforce.com/docs/atlas.en-us.integration_patterns_and_practices.meta/integ/integ_pat_selection_guide.htm)

**6. Own the failure.** If a reply disappears, mark the attempt unknown and check the destination by key. A missing receipt while a call is in flight proves little. Hold retries until the receiver can prevent duplicates or confirm non-delivery. The integration team owns reconciliation and alerts on the oldest unknown result. Sales Ops owns manual follow-up after the outcome is established. Use a switch to stop new submissions while keeping reconciliation available. A reversal needs a new authorized decision against the latest record.

### What to take to a steering meeting

| Proposed stage | Accountable lead | Evidence required to proceed |
| --- | --- | --- |
| Baseline and process choice | RevOps | Time matched manual cases to correct completion. Agree what forecast close means by segment. Check whether an existing Salesforce improvement would remove the work. |
| Synthetic sandbox proof | Salesforce admin and integration lead | Exercise two similar deals, low access, changed policy, correction, missing source, duplicate delivery and deletion. Resolve the owner of each exception. |
| Authorized shadow run | Product and data owners | Independently label fresh cases. Hide suggestions from sellers. Report missing sources, unsupported proposals, missed changes and mismatches by segment. |
| Opt-in, read-only trial | Seller champion and manager | Compare paired manual and assisted cases. Include review, corrections, manual entry and exceptions. Track week-two return among sellers with another eligible case. |
| Separate write decision | Business owner and system owner | Rehearse concurrent saves, lost response, disablement, downstream duplication and a controlled reversal in the sandbox. Require explicit approval to expand. |

**Proposed exit criteria to agree before the trial** · Aim for at least 25% lower median time to a correct result on matched work, no loss of accuracy, positive total time after exceptions and majority repeat use among eligible returning sellers. Pause on any observed wrong-record proposal, unauthorized disclosure or uncontrolled side effect. A small sample cannot establish safety. Record numerator, denominator, duration and uncertainty. These are proposed criteria, with no company outcomes measured.

## 1 · Discover the work before proposing an integration

Pick one team, one meeting type and one outcome. A good first experiment is an existing open opportunity after a commercial review. Limit the first company trial to Close Date suggestions, read-only. In the demo you can explore three fields. A real pilot has fewer dependencies if it starts with one.

Observe the workflow with approved examples. Ask a seller to show the last time a forecast slipped. Watch which systems they open, whose word they trust, what they retype and what they skip. Compare one easy deal with a deal involving procurement, a missing transcript or multiple open opportunities.

| Person | Ask for a concrete example | Evidence that changes the design |
| --- | --- | --- |
| Seller | “Show me what you do in the 10 minutes after a call. What would you still have to type?” | Screen switches, manual minutes, duplicate steps, reasons for abandoning work |
| Manager and RevOps | “What counted as closed on the last deal that moved quarters?” | Stage policy, forecast calendar, required corroboration, exceptions by segment |
| Salesforce admin | “Can two sellers see and edit the same fields? Show me the validation that might prevent a save.” | Record types, permission matrix, automation, ownership, currency and field definitions |
| Meeting platform owner | “Which in-scope meetings never produce a usable transcript, and when do the rest arrive?” | Coverage, finalization latency, speaker quality, corrections and source revisions |
| Privacy and security leads | “For which meetings may this purpose use text? Who may see excerpts, and how long may each copy live?” | Authorized purpose, exclusions, approved environment, deletion path, review ownership |
| Support lead | “Who handles a stale match at quarter end? What happens if the platform is down?” | Manual fallback, escalation owner, incident process, support cost |

**Decision point** · If the actual delay is waiting for finance, generating another suggestion may save little. Compare the proposed app with improving the existing Salesforce screen, creating a standard post-call checklist or simply clarifying the close policy. Select the cheapest intervention that addresses the observed delay. A valid outcome of discovery is to stop building.

## 2 · Write a data contract and test the gaps

Treat each row as a dependency to prove with a named owner. Bring mock payloads and a negative case to the design review. Use only synthetic examples in this project.

| Input and owner | Minimum evidence to request | Failure behavior to demonstrate |
| --- | --- | --- |
| Meeting inventory · meeting platform | Stable organization and meeting IDs, participant identities, organizer, local time, permitted purpose, final transcript version | Duplicate or delayed delivery creates no second case. Missing or ineligible sources stay on the manual path. |
| Speaker turns · meeting platform | Attribution, timestamps or line references, language and speaker confidence | Unknown speaker or revised source needs verification. Prior decisions cannot authorize changed evidence. |
| Account and opportunity · CRM team | User-visible contacts and roles, account, opportunity, record type, stage, currency, original value and freshness marker | Duplicated contact or multiple plausible deals requires seller resolution. A name or domain alone is insufficient. |
| Permissions · identity and admin teams | Authenticated user, org, object, record and field access for each read or future write | Suppress inaccessible data, recheck revocation and route errors to the owner. Never widen access just to improve coverage. |
| Policy · RevOps | Versioned definition of forecast close, scope, effective dates, escalation criteria and who can approve | Withhold an unsupported recommendation. A changed rule requires re-evaluation. |
| Decisions · product and audit owners | Review ID, target, source version, old/new values, reviewer, action, timestamp and reason code | Record exact decisions. Keep internal notes away from customer drafts. Test retention and deletion, including downstream copies. |

**The first data question is the denominator.** Request a permitted aggregate count of in-scope meetings from the scheduling inventory. Starting with transcript files silently excludes everything that failed upstream. Distinguish unavailable transcripts from excluded meetings and valid meetings with no field changes. Track each separately.

## 3 · Rehearse the integration failures

Run `make pilot-check` and `make execute-demo`. The first drill changes a deal after approval, removes Amount editability and closes a deal. The second simulates lost replies and rollback.

| Symptom | First response | Owner and signal |
| --- | --- | --- |
| Transcript absent by the agreed deadline | Use manual notes and reconcile the source inventory | Meeting platform team tracks missing and late counts |
| Contact fits two deals | Require independent order evidence or a seller question | Sales Ops tracks unresolved cases and age |
| Field hidden or deal changed | Withhold the field or invalidate the review and reload | CRM admin tracks permission denials and stale reviews |
| API budget nearly spent | Defer optional reads, use bounded backoff and preserve capacity to reconcile | Integration lead monitors [API usage and limits](https://developer.salesforce.com/blogs/2024/11/api-limits-and-monitoring-your-api-usage) |
| Update may have landed | Freeze that operation and check its receipt | Integration support tracks unknown count and oldest age |
| Sellers bypass the tool | Observe the next case, including retyping and waiting | Product owner measures skips and repeat use |

## 4 · Measure the full funnel

![Editable pilot assumptions with coverage, review rate and capacity](pilot.png)

In [Pilot lab](http://127.0.0.1:8023/pilot), each stage is a subset of the prior stage. All counts are hypothetical. The model assumes every in-scope meeting would otherwise require the same manual process.

| Stage | Example | Question to investigate |
| --- | ---: | --- |
| In scope | 100 | Are the meeting type and boundaries agreed before looking at results? |
| Usable transcript | 80 | What caused the other 20 to drop out? |
| Verified opportunity | 60 | Do missing contact roles, ambiguous deals or delays explain the gap? |
| Eligible for review | 50 | Separate permissions, withheld evidence and genuine no-change cases. |
| Reviewed | 30 | Does the seller see the suggestion before doing the work manually? |
| Correct and usable without a full redo | 24 | Was correctness independently checked, including the approvals? |

**30 / 50 = 60%** of eligible meetings reached review. **24 / 100 = 24%** of the whole cohort avoided manual rework. Neither rate measures the percentage of individual sellers who return.

Assume 12 minutes of manual work per meeting, three minutes of assistance for each review and one extra triage minute per early exception. All six unusable reviews incur full manual work in addition to review time.

```text
Baseline minutes     = 100 × 12                         = 1,200
Assisted minutes     = 76 × 12 + 30 × 3 + 50 × 1       = 1,052
Net capacity         = 1,200 − 1,052                    =   148 minutes
Break-even review    = (24 × 12 − 50 × 1) / 30         ≈  7.93 minutes
```

Select **Slow reviews**. At nine minutes, assisted work takes 1,232 minutes, adding 32 minutes. Select **Low adoption**. At 10 reviews and eight usable outcomes only 16 minutes are saved. These are sensitivity tests. They exclude implementation effort, operating costs and error costs. A faster but less accurate process fails the experiment.

**A design challenge** · Which improvement is worth more under these assumptions? Saving one minute on each of 30 reviews recovers 30 minutes. Converting three of six redos into equally accurate successful reviews recovers 36 minutes. Before changing the model, inspect those six failures. They could be permission problems or timing problems.

## 5 · Check adoption and practice stopping safely

**Adoption test** · Count returning week-one reviewers who use the tool again in week two, divided by week-one reviewers who have another eligible meeting in week two. Interview users who skipped the review. Ask what they had to retype, when the suggestion arrived and which piece of evidence they distrusted. A fast approval can reflect rubber-stamping. Audit some accepted suggestions and missed opportunities independently.

**Stop procedure** · The pilot lead pauses the affected path. The seller uses the existing manual workflow. The integration owner reconciles in-flight operations before replay, the incident owner controls investigation and records the minimal evidence, and the business owner signs off on a regression test before resumption. Reversing a CRM change is a separate authorized action.

## 6 · Your 30-minute practice assignment

- **5 minutes** · Write the business outcome and one reason an existing Salesforce workflow might solve the problem more cheaply.
- **10 minutes** · Run the drills. Pick one data failure and one adoption failure. Assign an owner and a fallback to each.
- **10 minutes** · Predict the break-even review time, then change one input at a time in the calculator. Identify the first assumption worth measuring.
- **5 minutes** · Give a one-minute recommendation to a sales director. State the evidence, remaining uncertainty and the smallest next experiment.

Use this decision record after every future feature.

| Question | Example entry for MeetingOS |
| --- | --- |
| Which step disappears for the user? | The seller should no longer have to search the transcript for a date. Verify by observation. |
| What input or approval could prevent delivery? | Missing transcript entitlement, weak contact roles or disputed forecast policy |
| What has actually been demonstrated? | Local validation, revision checks, duplicate protection and manual reapproval in a synthetic case |
| What would change the decision? | Excess review time, wrong-record errors, low repeat use or failure to obtain authorized source data |
| Who owns the next experiment? | RevOps and a seller champion measure manual work. The CRM admin tests representative access. |
| Current decision | Continue synthetic testing and discovery. No live integration or rollout approval. |
