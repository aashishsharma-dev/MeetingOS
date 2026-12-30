# Week 8 · Can we defend this release?

[Rehearse in three minutes](demo-script.md) · [Follow the architecture](architecture.md) · [Plan a company trial](company-pilot.md)

**Release decision** · Ready to demonstrate a working local prototype and start discovery. Keep real data and external writes out. We have evidence about synthetic behavior. We have yet to establish data availability, safe access in an actual org, correct outcomes on unseen language or seller adoption.

## 1 · Start from the business decision

A customer confirms an October signature. The forecast still says September. Before moving a deal across a calendar quarter, work through four questions.

| Question | Northbank demonstration | Evidence a company must provide |
| --- | --- | --- |
| Which opportunity? | The same customer has O05 and O06. Order NB-1078 supports O06. | Authorized order source and contact roles. A copied number in this demo is only practice. |
| Is this a forecast event? | The rule assumes final signature sets Close Date and other conditions are clear. The deal is still in Qualification. | RevOps policy, fiscal periods and proof of outstanding conditions. If receipt of a PO governs close, ask for the PO date. |
| Who approved what? | The seller approves only the new date on O06 version 1. | Authenticated identity, field access, current policy and an approval tied to the exact evidence. |
| What actually changed? | One local receipt, version 2, no task and Amount unchanged. | Destination evidence and reconciliation, including any side effects triggered by automation. |

This is the skill to practice as a technical product owner. Take one plausible claim and identify the independent sources needed to turn it into an authorized action.

## 2 · Rehearse the failure before the success

1. Open Terminal in the project folder. In a new checkout use `make setup-demo` once. Run `make showcase` and open [the rehearsal](http://127.0.0.1:8024/meetings). On the prepared Mac the environment already exists.
2. Choose **Northbank rollout** and **Save & find opportunity**. The [intake service](../meetingos/intake.py) derives a stable case ID from the normalized source. Renaming the meeting cannot create another case. A company should use source identities and revision numbers.
3. Enter **NB-1078**. Select **Confirm O05**. Expect a refusal and stay on the same page. Select **Confirm O06**. You have verified a destination. You have granted no permission to edit it.
4. Find Theo’s exact sentence, the proposed October 22, 2027 date and the caution about Qualification. Assume the policy and owner checks have passed for this exercise. **Approve** the date alone. Leave Amount pending and the task unchecked. The first approval leaves O06 at v1.
5. Select **Timeout after save** and **Apply to mock CRM**. Once the result is unknown, select **Check outcome**. Verify September 15 → October 22, O06 v1 → v2 and no task. USD 149,000 was proposed. USD 126,000 remains in CRM.
6. Choose **Replay same request**. Compare receipt IDs and record versions. The receiver recognizes one logical operation across multiple deliveries. This property is called **idempotency**. The local sender and mock receiver share a database. A remote receiver must independently support safe recovery.
7. Stop with Control-C. Start again to practice. Normal shutdown discards that temporary database. The persistent workspace at [port 8023](http://127.0.0.1:8023/meetings) is independent.

**Why retain separate steps?** A global “approve everything” button would hide the distinction between target, field decision and effect. A Salesforce validation rule can invalidate a proposed edit even when the seller picked the right record. Approval may also expire before delivery. Re-read the record at that boundary.

## 3 · Evaluate the right outcome

| Check | What happened | What to infer |
| --- | --- | --- |
| `make test` and optional PostgreSQL run | 197 tests passed using SQLite and again with a private PostgreSQL 16 cluster. Some exercises always use SQLite. | Expected software behavior, including the documented miss. These are the same tests twice. |
| `make evaluate-workflow` | 19/20 exact synthetic outcomes with scripted sellers. 14/14 correctly required no write. 5/6 intended updates applied. | A 95% overall fraction hides a missed valid update. The small set favors cases without writes. |
| Proof and replay | Five successful operations, five matching replays, two new tasks. | No observed extra effect in those five replays. This does not establish an incident rate. |
| `make score` | Rules found 29/32 labeled mentions with 1 extra. Qwen found 12/32 with 17 extras. | Rescored saved predictions on ten separate transcripts. No live inference this week. Rules drive the connected path. |
| `make timing` | Local p50 **163.1 ms**, p95 **190.8 ms**. | Six in-process API requests per successful journey. Seller time and Salesforce latency are unknown. |

**Investigate the miss.** W18 says “The total contract value is now CAD 72,500 and Finance has formally approved it.” Extraction found the amount. Policy could not link “it” to that amount with enough certainty, so no proposal reached the seller. This is a false negative. The safer next test includes two prices, monthly fees, tax and revoked approval. Adding a special case for one sentence would make a weak evaluation look better.

**Audit the labels too.** W17 originally asked to set a budget flag already true. The earlier review corrected that expectation after checking the seed row. The [inputs](../evaluations/workflow_inputs.json) and [expected outcomes](../evaluations/workflow_labels.json) are separate, but familiar. Before expanding, freeze policy, collect a fresh set of at least 50 cases, group similar meetings, and reserve an unseen split. Have a seller and RevOps independently assess target, quote, field, value and action. Resolve disagreements before scoring. Track wrong-record proposals even if no write occurred.

## 4 · Remove steps and measure the effect

| Change | Before | Now |
| --- | ---: | ---: |
| Pinned packages needed for a clean local demo | 29 | 22 |
| Fresh environment on this Mac, allocated KiB | 86,360 | 58,200 |
| Uncompressed CSS requested by Meetings | 13,363 bytes | 8,487 bytes |
| Uncompressed CSS requested by seller review | 18,804 bytes | 12,003 bytes |
| Directory reloads after saving a new unmatched case | 1 | 0 |

The home route now opens Meetings. The match screen focuses on the deal and evidence. One **All meetings** link returns to history. The old [Acme exercise](http://127.0.0.1:8023/acme) and Pilot lab load their own styles. Removed an unused screenshot and duplicate navigation. Tests and PostgreSQL support install with `make setup`. No new app package, queue, background service or database migration.

**Measurement method** · Compared the prior checkout and fresh demo installs with `du -sk .venv` immediately after setup on Intel macOS, Python 3.14.0. File allocation varies. Sum the two linked stylesheets per screen with `wc -c`. The [timing script](../evaluations/timing.py) discards one warm-up, then times 30 independent runs with fresh SQLite after initialization using the nearest rank. It saves, confirms, reads, approves, executes and reads back the result. It checks the resulting date, untouched amount and proof. It excludes network, rendering, setup, human deliberation and model calls. No before/after latency claim follows from the CSS change.

## 5 · Decide whether to release

- **Local checks passed.** A fresh installation started twice with empty practice history. The full development install also passed. Browser checks covered keyboard use, narrow layouts down to 320 pixels, the blocked choice, correction, rejection, timeouts and replay. All 48 rows across 14 application tables matched the local snapshot after restart.
- **Review the boundary.** This is a single simulated reviewer on loopback. Any local client can act as that reviewer. SQLite contains plaintext. A temporary session is convenient for rehearsal. Use fictional data even there. [Retention and security review](security.md)
- **Recover a local release.** Stop the affected instance. Preserve the original database and its backup. Keep prior code in a separate directory. Check `/health`, schema `0004_execution` and the receipt count on a compatible copy before using it. Never reset an uncertain operation to make a demo work. Resolve it using the logged operation. No schema change was required this week.
- **Company decision.** Ask for permission to investigate one Close Date workflow. [The company guide](company-pilot.md) covers the owner, integration design, sample, criteria and manual fallback. Keep external writes disabled until a separate review of sandbox evidence.

## 6 · Present the product and challenge the value

Lead with the two open opportunities. Show the blocked selection and unchanged Amount before quoting an accuracy figure. Explain why you kept rules in the critical path. End with W18 and the smallest experiment that changes the decision.

**Five-minute exercise** · In [Pilot lab](http://127.0.0.1:8023/pilot), use the example of 100 meetings, 50 eligible, 30 reviewed and 24 usable. At 12 manual minutes, 3 assisted minutes and 1 minute for each early exception, the model returns 24 × 12 − 30 × 3 − 50 × 1 = **148 minutes** of capacity. Change assisted time to 9. The same workflow now **costs 32 minutes**. Break-even is about 7.93 minutes. Both are assumptions. Which seller step would you observe tomorrow, and how would you count the people who skip it?

**Checkpoint** · Without looking at the screen, explain why correct extraction can lead to a withheld change, why a successful database test cannot prove adoption, and why checking for a stale record and checking for a prior receipt solve different problems.
