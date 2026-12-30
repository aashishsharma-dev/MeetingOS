# Week 5 · Seller review and renewed approval

[Review a synthetic deal](http://127.0.0.1:8023/seller) · [Try the pilot lab](http://127.0.0.1:8023/pilot) · [Plan a company rollout](company-pilot.md)

**Problem** · A seller approves an October 1 close date and rejects the budget change. An hour later legal moves the date to October 8. A single “meeting approved” checkbox cannot tell you whether that new date has ever been reviewed.

**What we built** · Three independent field decisions with current CRM values, highlighted source text, edit checks, explicit approval, rejection reasons, questions, a local unsent draft and field history. A separate pilot lab explores whether this process would save any work across a team.

**Why** · A seller can preserve one good recommendation while correcting another. A reviewer can reconstruct the value, source and policy behind each decision. An implementation lead can identify where data and workflow gaps erase the expected savings.

## 1 · Pick a record and identify the source

Open **Seller review**. If needed, run `make run` from the project folder first. [R01](../data/seller_review.json) is a separate synthetic June 22 follow-up about Northbank Foods, order NB-1078. It links explicitly to Retail Portal Rollout, O06. The local policy assumes final signature defines forecast close and all other dependencies are clear. This follow-up provides stronger evidence than the original M03. Your saved M03 and its match decision are independent.

![Three separate recommendations for O06](seller.png)

In [recommendations.py](../meetingos/recommendations.py), `field_decisions()` applies Week 4 policy to Week 2 evidence and the Week 3 match. The review reuses one set of verified CRM reads within each request. [seller.py](../meetingos/seller.py) supplies the trusted exercise input. Browser-controlled Week 4 assumptions cannot generate seller decisions.

## 2 · Read one field at a time

Each row is like a separate approval request in a Salesforce screen flow. Select it to inspect the current and proposed value, speaker, quote, line, risk and uncertainty. The values below are the seeded exercise values.

| Field | Current | Proposed | Review question |
| --- | --- | --- | --- |
| Close Date | Sep 15, 2027 | Oct 1, 2027 | Why is the deal still in Qualification? Does final signature represent forecast close? |
| Amount | USD 126,000 | USD 138,000 | Is this the approved total in the deal currency? |
| Budget confirmed | No | Yes | Does the customer statement meet the internal evidence requirement? |

## 3 · Work the queue

Use this sequence in a fresh exercise. The scenario is designed to test disagreement between fields.

1. Select **Close date**. Read Theo's statement and the forecast assumption. Choose **Approve**. Review revision 1. The CRM value stays September 15.
2. Inspect **Amount** and choose **Approve** independently. Two decisions are now approved locally.
3. Select **Budget confirmed**. Choose **Reject**. Enter “Finance sign-off is missing from the approval file” as an example internal reason. Choose **Reject field**. A rejection excludes only that change.
4. Return to **Close date**. Choose **Edit → Use simulated reply**. A separate fictional June 23 correction supplies October 8. Explain the correction and choose **Save edit**. Revision 2 now needs renewed approval. Amount stays approved. Budget stays rejected.
5. Open **Field history**. Compare the original quote and the correction. Choose **Renew approval** only after checking the new evidence. Revision 3 records this decision. Refresh the page and verify it persists.

![A corrected date waiting for renewed approval while the earlier quote remains in history](seller-renewal.png)

The screenshot isolates the date change. The other fields are independent, so their status depends on which steps you have completed.

## 4 · Try a value without supporting evidence

Select **Amount → Edit** and enter 140000. Add a reason and save. **Needs evidence** prevents approval because the cited source supports USD 138,000. A private note cannot supply customer evidence. You may restore the supported amount or use the separate simulated USD 135,000 correction. Once applied, that correction supersedes the earlier quote. Reverting a value never restores an old approval automatically.

Try **Ask for clarification**. Enter “Can you confirm the final contract amount in USD?” Choose **Save question**. Open **Follow-up draft**. Only open questions appear alongside a generated greeting and sign-off. Internal rejection and edit notes stay in field history. No message is sent. **Reopen for review** lets the seller reconsider a rejection or remove an open question from the draft. Reopening alone supplies no evidence.

## 5 · Understand the engineering

[See the state diagram](diagrams/seller.png). A state machine is a list of permitted transitions. A database transaction keeps the evidence check and the saved decision together.

| Component | Implementation | Why it exists |
| --- | --- | --- |
| Typed command | `Decision` in [seller.py](../meetingos/seller.py) | Restrict fields and actions. Only edits can submit a value. |
| Context and revision | `review()` and `build_item()` | Recompute the match, current record, metadata, evidence and policy. Bind the request to one field revision. |
| Transition | `record()` | Validate the proposed action, typed value, reason and optional simulated correction. A changed value is never approved on save. |
| History | [seller_events](../meetingos/schema_v3.py) | Insert one row per action with the actor, version, note and evidence snapshot. Prior decisions are retained. |
| UI | [seller.js](../meetingos/web/seller.js) | Render the server result. Keep rejected, unsupported and unchanged values out of approval. |

### When a new decision is required

| Event | Current behavior |
| --- | --- |
| Edit a supported, approved date or amount | Previous approval expires. Confirm the new version separately. |
| Save a different, unsupported value | Hold for evidence. Approval stays unavailable until the value is supported. |
| Set the value equal to CRM | Suppress the change. No approval is needed. |
| Reject or ask about an approved field | Remove its active approval. Reopen explicitly to reconsider it. |
| Decide another independent field | Preserve this decision if the shared context has stayed the same. |
| Change the underlying opportunity version, record data, shared evidence or policy | Rebuild on the next request. Prior approvals are historical. Eligible changes need fresh decisions. Shared changes can affect multiple fields. |
| Change the target or lose access | Stop or withhold affected fields. A fresh click cannot override eligibility. |
| Retry the latest identical command | Return the saved decision without an extra event. A conflicting stale tab must reload. |

The field revision counts seller actions. The CRM version identifies the source record. Approving revision 3 can still refer to CRM version 1. The [Week 6 executor](week-6.md) revalidates the exact value, source, permissions and version. Stop after approval to practice Week 5 alone.

## 6 · Verify independently

```bash
make seller-demo
make pilot-check
.venv/bin/python -m pytest -q tests/test_seller.py
```

The demos use temporary in-memory databases. The first reproduces the three-field workflow. The second exercises a retry, a concurrent CRM change, a restricted field and a closed opportunity. To repeat the browser exercise from a blank history, stop the local server and run `MEETINGOS_WORKSPACE=week5practice make run` with a new workspace name.

**Five-minute exercise** · Open the same review in two tabs. Approve a pending field in tab one. Try rejecting the older version in tab two. Explain the refusal and reload. Then identify what information a support analyst would need to distinguish a delayed response from two different seller decisions.


## State diagram

```mermaid
flowchart TD
  S["Rebuild record, evidence and access"] --> T{"Eligible field change?"}
  T -->|No| X["Withhold or block"]
  T -->|Yes| P["Pending seller review"]
  P -->|Approve| A["Approved locally"]
  P -->|Reject or ask| Q["Rejected or needs clarification"]
  Q -->|Reopen| R["Recheck current support"]
  P -->|Edit| E["Save new revision"]
  A -->|Edit| E
  A -->|Reject or ask| Q
  E --> R
  R -->|Supported change| P
  R -->|Evidence missing| U["Needs evidence"]
  R -->|Same as CRM| N["No change"]
  U -->|Edit| E
  N -->|Edit| E
```

A different source version is checked before any transition. [Week 6](week-6.md) covers uncertain outcomes. Practice deciding whether the workflow is worth deploying with [the company pilot exercise](company-pilot.md).
