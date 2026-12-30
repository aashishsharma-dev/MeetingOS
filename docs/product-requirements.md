# MeetingOS product requirements

**Decision to support** · After a customer call, which changes should a seller make to a specific opportunity, and what evidence supports each one?

## Problem and users

Sellers retype commitments, amounts and dates from meeting notes. A tentative budget can become a forecast, a request can turn into a promise, and a second opportunity at the same account can receive the wrong update. Meridian Systems is the fictional vendor for every scenario.

| Persona | Job to be done | Priority |
| --- | --- | --- |
| Sales representative | Verify each change quickly, own the final decision and know what was recorded. | First user |
| Sales manager | Understand why a close date moved and spot unresolved risk. | Later |
| Client operations specialist | Track missing onboarding documents and handoffs without duplicating work. | Later |
| Business systems administrator | Configure permissions, investigate failures and suspend unsafe actions. | Later |

**Today** · Read the notes, find the account and deal, reconcile values, enter updates, write tasks and draft a reply. The rationale may remain in personal notes.

**Target** · Submit a dated transcript, confirm the deal if necessary, inspect a field comparison beside the speaker's exact words, decide each change, then run a separate simulation. Check the receipt, open follow-ups and unsent draft.

## Functional scope

**Week 1 demonstration.** One local seller reviews a deterministic extraction of M01 on a responsive FastAPI page or follows the example in the CLI. Confirm the participant email and the opportunity relationship against the mock CRM. Load field metadata, propose supported differences and expose the source record, original and proposed values, excerpt, speaker, line, rationale, validation result, uncertainty, risk and approval requirement. Support a selection of changes and rejection with a reason. Persist decisions, revalidate before writing and return a durable receipt for the simulated update.

**Eight-week MVP.** Accept short synthetic English transcripts with date, time zone and participant information. Distinguish confirmed facts, tentative statements, conflicting accounts and requests. Withhold unsupported changes and route ambiguous matches for clarification. Support corrections with fresh approval, propose deduplicated tasks and prepare an unsent follow-up. Retain review history and compare extraction against a fixed baseline. Keep the sales workflow narrow enough to run offline.

**Exclusions.** No employer or customer data, real CRM writes, live Salesforce credentials, message delivery, automatic external actions or deployment. Recording ingestion, a client operations workflow, multi-user access and a full analytics suite are separate milestones.

## Non-functional requirements

- **Integrity.** The server owns allowed fields, record access and validation. Treat transcript and CRM text as untrusted. A decision binds the reviewed record, version and exact values. Commit the approved changes and receipt together.
- **Recovery.** A retry must be safe after a restart. A stale version, revoked permission or failed write must leave the opportunity unchanged by that attempt. Preserve the reason for review.
- **Usability and privacy.** Show simulation status, support keyboard review and communicate errors in text. Keep synthetic data local. Exclude raw transcripts, secrets and private model reasoning from operational logs.

## Week 1 acceptance checks

1. Start with the seed data. M01 links Sarah Johnson at Acme Corporation to O01, Enterprise Platform Expansion. The second Acme opportunity stays untouched. An inconsistent contact or target blocks execution.
2. Show exactly three proposed changes. Line 1 supports USD 250,000 → 350,000 and Budget confirmed No → Yes. Line 2 supports the July 31 → September 30, 2027 target. Keep Qualification. Leave “next Tuesday” unresolved.
3. Approve a subset. In a fresh workspace, reject the whole review with a reason. Approval alone leaves CRM unchanged. Separate execution changes only approved fields and records a receipt with an audit trail.
4. Replay the meeting and retry execution. Find the original outcome with no second update. In a separate trial, change the record after review and verify that newer data survives.

## Success measures

These are proposed thresholds. The demonstration provides no estimate of deployment accuracy or money saved.

| Question | Measurement and target |
| --- | --- |
| Can the seller trust the action? | Zero unauthorized, stale, unapproved or duplicate writes across the safety cases. Every executed field must trace to a decision and an exact quote. |
| Does extraction help? | On a later, independently labeled holdout, aim for at least 90% precision and 80% recall on exact record, field and value matches. Count abstentions against recall. Publish counts and failures. |
| Does review save time? | In a later paired trial, compare median active minutes from opening a transcript to a correct saved result on matched cases. Aim for a 25% reduction with no increase in incorrect updates. Record corrections and rejections separately. |
