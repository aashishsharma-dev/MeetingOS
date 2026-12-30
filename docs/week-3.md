# Week 3 · Which Northbank deal did legal mean?

[Open M03 in Deal matching](http://127.0.0.1:8023/resolve?meeting=M03) · [See the decision flow](diagrams/matching.png) · [Inspect the source meeting](../data/meetings.json)

**Your role** · You own the opportunity pipeline at Meridian Systems, the fictional seller. Northbank Foods is a customer. An incorrect forecast could move revenue between quarters. Work through the meeting once as a seller and once as the engineer designing the controls.

Start the local app with `make run` from the project folder if needed. For a disposable walkthrough at any point, run `make match-demo` in a second terminal. It leaves the browser workspace alone.

## 1 · Separate a fact from its target

Read M03, recorded June 15, 2027. Pause before opening the simulated reply.

> **Theo Okafor** — Legal confirmed October 1, 2027 for signing the rollout contract.
>
> **Avery Brooks** — Which rollout did they mean, distribution or retail?
>
> **Rina Park** — The note doesn't say. I'll check the order number with legal.

Week 2's rules extract a confirmed date of **2027-10-01** from line 1. The word “confirmed” describes what Theo said. Avery mentions both projects in a question. Rina promises to check. Neither line resolves the choice.

**Entity resolution** connects people and business events to specific record IDs. Think of a Salesforce Flow with Get Records and a Decision element. When several records may qualify, collect them and count them. Returning the first row would hide the ambiguity.

![Northbank meeting with two eligible deals and no target selected](deal-matching.png)

## 2 · Resolve the person, then follow the account lookup

The meeting has a participant email but no trusted opportunity ID. In [crm.py](../meetingos/crm.py), follow `identify()`.

1. Trim spaces and compare lowercase email addresses. The mock finds `theo.okafor@northbankfoods.example` on **Theo Okafor · C05**.
2. Read up to two contacts. Zero means missing, one permits the next step, two already prove a collision. A duplicate, alias or unknown address may need human verification. Guessing by name or domain could select another employee.
3. Follow the contact's `account_id` to **Northbank Foods · A03**. This narrows the set of deals. One contact can work on several projects for that account.

The equivalent first read in Salesforce might look like this. The examples use Apex bind variables and illustrate the design. The running app uses SQLAlchemy against local tables.

```sql
SELECT Id, AccountId
FROM Contact
WHERE Email = :participantEmail
LIMIT 2
```

## 3 · Build a shortlist

In `related_deals()`, require agreement on account and primary contact. If the meeting already has a trusted deal link, also require that ID. An inconsistent link stops the flow. [matching.py](../meetingos/matching.py) then checks the stage metadata, open status and mock record write flag for this update-oriented workflow.

Salesforce uses [Opportunity Contact Roles](https://trailhead.salesforce.com/content/learn/modules/leads_opportunities_lightning_experience/work-your-opportunities) to describe how people participate in a deal. The example uses [ContactId, OpportunityId and IsPrimary](https://developer.salesforce.com/docs/platform/field-reference/references/field-reference/salesforce-field-reference-opportunitycontactrole.html). Our local schema simplifies this to one primary contact per opportunity. A primary-only policy can miss a deal when the meeting is with a technical evaluator. In that case, verify the relationship with the seller.

```sql
SELECT Id, Name, StageName, CloseDate, Amount, OwnerId
FROM Opportunity
WHERE AccountId = :accountId AND IsClosed = false
AND Id IN (
    SELECT OpportunityId FROM OpportunityContactRole
    WHERE ContactId = :contactId AND IsPrimary = true
)
```

The [SOQL semi-join](https://developer.salesforce.com/docs/platform/salesforce-soql-sosl/guide/sforce-api-calls-soql-select-comparisonoperators.html) keeps only opportunities with the qualifying contact role. [IsClosed](https://developer.salesforce.com/docs/platform/field-reference/references/field-reference/salesforce-field-reference-opportunity.html) avoids hardcoding an org's closed stage names. For a trusted link add `AND Id = :linkedOpportunityId`. Evaluate user access separately. The query alone cannot establish update permission.

| Evidence on June 15 | O05 · Distribution Center Rollout | O06 · Retail Portal Rollout |
| --- | --- | --- |
| Account / primary contact | A03 / C05 | A03 / C05 |
| Owner | Avery Brooks | Avery Brooks |
| Current close | September 15, 2027 | September 15, 2027 |
| Stage | Proposal/Price Quote | Qualification |
| Amount | USD 142,000 | USD 126,000 |
| Mock order reference | NB-1042 | NB-1078 |

**Stop here.** Both records pass. A later stage might sound plausible for a signing discussion, yet the speakers never tie the contract to that stage or an amount. A ranking model could order the options for review. No score would supply the missing evidence. The correct response is `ambiguous`, with `target_id` set to `null`.

## 4 · Ask the smallest question that can settle the tie

“Which order number did legal confirm for October 1?”

1. Choose **Show simulated reply**. This opens a separate, fictional follow-up from [matching.json](../data/matching.json). It sends no message. The order references and reply were created for this exercise. The original transcript remains unchanged.
2. Rina's simulated reply names **NB-1078**. Compare that reference across the eligible records. The server checks the customer context and requires exactly one matching reference. Missing and duplicate matches stop the exercise.
3. Select **O05** first. Observe the mismatch and disabled **Confirm match**. The API also refuses that choice.
4. Select **O06 · Retail Portal Rollout**. Read the evidence, then choose **Confirm match**. Expand **Match history** and reload. The clarification and the human decision persist locally.

![O06 selected against the simulated reply and ready for explicit confirmation](deal-choice.png)

## 5 · Review what the system saved

Open [M03's local JSON](http://127.0.0.1:8023/api/matches/M03). Trace these three states. A linked meeting such as [M01](http://127.0.0.1:8023/resolve?meeting=M01) follows a separate branch.

| When | status | target_id | What was saved |
| --- | --- | --- | --- |
| First open | ambiguous | null | Nothing |
| Reply shown | needs_confirmation | null | Clarification event |
| Seller confirms | confirmed | O06 | Selected ID, version, reason and supporting context |

Read `inspect_match()`, `verified_choice()` and `record_decision()` in [matching.py](../meetingos/matching.py). Each submission rebuilds the allowed choices. A revision identifies the evidence and phase the seller saw. A changed deal version, transcript, permission or candidate set can make the old decision stale. Identical retries reuse the decision. A conflicting second choice is refused. These are **freshness** and **idempotency** checks.

The opportunity still shows **September 15**. Match history lives in [match_events](data-model.md). No field approval, opportunity update or task was created. Even an editable CloseDate needs separate business validation. Does a scheduled signature date meet the team's definition of forecast close?

## 6 · Verify it independently

From the MeetingOS folder, run the following.

```bash
make match-demo
.venv/bin/python -m pytest -q tests/test_matching.py
curl -fsS http://127.0.0.1:8023/api/matches/M03 | python3 -m json.tool
```

The first command rehearses the entire choice in a temporary database. The second exercises failure cases. The third inspects your saved session while the server is running. To start fresh without deleting history, stop the server and run `MEETINGOS_WORKSPACE=week3practice make run` with an unused name.

**Five-minute exercise** · Predict the outcome if legal said NB-1042 instead. Run the following test and read the assertion in [test_matching.py](../tests/test_matching.py). It changes just the reply in memory. Then explain why [M04](http://127.0.0.1:8023/resolve?meeting=M04) stops with a known deal and why [M05](http://127.0.0.1:8023/resolve?meeting=M05) can identify its deal while the date remains uncertain.

```bash
.venv/bin/python -m pytest -v tests/test_matching.py -k order_reference_lookup
```

**Check your answer** · NB-1042 supports O05. M04 is closed. M05 has a verified record and conflicting statements about its date. Each case tests a different decision.


## Decision flow

```mermaid
flowchart TD
    A["Saved meeting and participant email"] --> B{"One contact with an account?"}
    B -->|No| X["Verify the participant"]
    B -->|Yes| C["Filter open, writable deals by account and primary contact"]
    C --> D{"Trusted deal link?"}
    D -->|Yes| E{"Linked deal eligible?"}
    E -->|No| Y["Stop and verify the link"]
    E -->|Yes| L["Verified link"]
    D -->|No| F{"Any eligible deals?"}
    F -->|No| Z["Check role and record access"]
    F -->|Yes| G["Show choices and seek evidence"]
    G --> H{"M03 order matches one deal?"}
    H -->|No| V["Keep the meeting unresolved"]
    H -->|Yes| I["Seller selects and confirms"]
    I --> J{"Still valid?"}
    J -->|No| W["Refresh and review again"]
    J -->|Yes| K["Save local match history"]
    K --> N["Field approval remains separate"]
    L --> N
```

This flow illustrates M03 and the existing linked examples. An unlinked meeting without a scripted follow-up requires a seller choice with a reason, even for a single candidate. Only the five saved synthetic meetings participate. See [the Salesforce integration notes](salesforce-integration.md) for describe metadata, authorization and the proposed OAuth boundary. Week 4 will evaluate the actual field recommendation.
