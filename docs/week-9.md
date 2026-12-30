# Week 9 · Your first morning as a seller

[Open the seller inbox](http://127.0.0.1:8023/) · [Open practice separately](http://127.0.0.1:8023/learn) · [Run locally](../README.md) · [Company pilot](company-pilot.md)

You’re Avery Brooks, an account executive at the fictional vendor Meridian Systems. It’s 9:30 a.m. Central on Wednesday, July 21, 2027. You just finished a call with Theo Okafor at Northbank Foods. You have another meeting in a few minutes. What can you safely update now, and what do you still owe Theo?

## 1 · See what needs your attention

Open **Inbox**. Five finished calls arrive from a [local feed](../data/workday.json) at startup. Three have possible Salesforce changes. **Meetings** also keeps the other two. For example, **Dispatch pilot check-in** has a customer request and no proposed changes. A request can be worth tracking without changing a deal.

![Avery’s inbox after the Northbank meeting](seller-inbox.png)

The feed simulates the point when a transcript becomes available. There is no live recording, calendar, inbox notification or meeting provider. The call dates belong to the fictional calendar. Activity timestamps reflect when you actually use the app.

## 2 · Verify the opportunity

Open **Retail portal rollout** with **Review meeting**. Check the invitation reference against the two open records.

| Opportunity | Order | What you can conclude |
| --- | --- | --- |
| O05 | NB-1042 | Right customer, different order. |
| O06 · Retail Portal Rollout | NB-1078 | Matches the invitation. Confirm this opportunity. |

Choose **Confirm opportunity** on O06. This saves the relationship. It makes no CRM change. A contact match answers who attended. It cannot establish which of two contracts they discussed. The server checks the order independently of the transcript and rejects O05 even if someone submits its ID directly.

## 3 · Decide each field on its own evidence

| Field | Current → proposed | Try this |
| --- | --- | --- |
| Close date | Sep 15 → Oct 22, 2027 | Follow **View line 2**. Theo confirmed signing. The deal is still in Qualification. Choose **Ask for clarification**, enter “Do we still need a purchase order before close?” and select **Save question**. |
| Amount | USD 126,000 → USD 149,000 | Line 3 explicitly identifies the approved contract value. Choose **Approve** here only. |
| Budget confirmed | No → Yes | Leave pending for this run. A seller can also **Reject** with a private reason and **Reopen** later. |

**Why hold the date?** Meridian’s sample forecast policy uses final signature. If company policy requires a purchase order or another condition remains open, the signature alone cannot justify moving the forecast into the next calendar quarter. Ask RevOps what closes the deal and confirm any missing condition with the customer.

**Open draft** before applying. Check that it includes Avery’s handoff commitment and the question. Only explicit seller commitments and current questions are added. Customer requests do not become promises. Private rejection notes stay out. Edit or copy the text locally. No message is sent. Draft edits last in this tab until reload or a change to the source draft.

## 4 · Review the exact write

**Approve** records your decision. The current Amount is still USD 126,000. Click **Review & apply**. Look for Northbank Foods, Retail Portal Rollout (O06), one Amount change and two excluded fields. Cancel if any detail is wrong.

![Final review with only Amount included](seller-confirmation.png)

Choose **Apply to Salesforce** in the **local simulation**. A receipt shows O06 moving from version 1 to 2. Confirm that Amount is USD 149,000, Close date is September 15, Budget confirmed is No and no task was created. A partial update leaves the meeting open. Your earlier question is still visible, but the record version changed. Reopen and reassess it before including it in a new draft.

![One receipt and the two outstanding decisions](seller-receipt.png)

## 5 · Get back to selling

- **Activity** distinguishes decisions from completed saves. Refresh and open the entry to verify the same receipt. If a save is unconfirmed, use **Check outcome**. After a browser interruption, refresh first. The server checks the existing operation before offering a retry.
- **Action items** separates Theo’s request for a revised proposal by July 22 from Avery’s commitment to schedule a handoff by July 26. Checking an item records personal completion only. A Salesforce task requires a separate opt-in on an eligible Close date plan.
- **Meetings** lets you search by contact, account, meeting or order. Select **Needs review** to resume work across calls.

## Practice the exception

In a fresh rehearsal, approve Amount and then edit it to 147000 with a reason. The approval disappears. The edit lacks supporting evidence, so the app withholds approval. Restore 149000 with a reason and select **Renew approval**. Close the final review without applying. Reload and explain which values are approved and which values are saved.

Use `make showcase` for a fresh temporary seller inbox on port 8024. The separate [practice hub](http://127.0.0.1:8023/learn) contains manual transcript intake, extraction, matching, policy, seller recovery, pilot and Acme exercises. Its saved records cannot affect Avery’s opportunities. Use the MeetingOS logo in a practice exercise to return to that hub.

## What changed under the hood

| Seller need | Implementation and trade-off |
| --- | --- |
| Start with the finished call | [Workday](../meetingos/workday.py) imports a bounded feed and reuses the same source on restart. Rules extract evidence. The full five-call view is inexpensive locally. A company feed would need source IDs, revisions, authorization and paginated summaries with on-demand detail. |
| Trust the recommendation | [Matching](../meetingos/matching.py) checks the deal and [review](../meetingos/seller.py) binds each decision to the source, target, version, policy and value. A changed context can invalidate prior approval. |
| Apply once | [Execution](../meetingos/execution.py) builds a plan on the server and checks it again before committing. Repeating the same request returns its proof. Recovery here depends on a shared local database. A real destination needs independent proof and concurrency controls. |
| Keep the interface focused | [Seller views](../meetingos/web/inbox.js) share a small client and one service. [One new table](../meetingos/schema_v5.py) tracks completed lines. The practice and seller workspaces use separate SQLite files and the same business rules. No new runtime packages. |

## How to tell whether a company needs this

With authorization, watch a seller finish a call and update a deal manually. Count total minutes, missing changes, corrections, duplicate tasks and switches between applications. Ask the seller where a review would be easiest to notice, including an existing CRM or team workspace. A separate inbox is a design hypothesis.

Ask the meetings administrator how final transcripts and corrections arrive, the Salesforce administrator how order links, access and automation work, and RevOps which milestone drives Close Date. Agree on retention and audit access with the appropriate owners. Start read-only. Compare the same work against the manual baseline and ask sellers to explain what they expect the final button to change. Keep the manual path. Pause on a wrong target, unauthorized exposure or an unexplained write.

**Evidence today.** Browser checks covered desktop and mobile, a lost response, editing, renewed approval and a single-field receipt. The independent scripted workflow exercise still matches 19 of 20 development cases. W18 misses a valid phrasing of an approved total. The automated tests and scripted outcomes do not measure real adoption, production accuracy or time saved.
