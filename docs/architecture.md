# How a meeting becomes one safe mock update

**Start with the boundary.** A proposed value, a seller's decision and a completed update are three different records. A customer can influence the first through meeting evidence. Only the reviewer can approve the second. Only server code can perform the third.

[Open the architecture image](diagrams/system.png) · [Open the sequence image](diagrams/sequence.png) · [Explore the schema](data-model.md)

## Current application

![From a saved transcript to the confirmed deal, reviewed changes and execution proof](diagrams/workflow.png)

The [seller experience](week-9.md) and learning tools share one FastAPI service. Each workspace has independent storage. A seller can review a completed meeting without running an exercise.

```mermaid
flowchart LR
    feed["Fictional meeting ends"] --> day["Seller inbox /"]
    day --> match["Verify order and opportunity"]
    match --> review["Decide fields"]
    review --> plan["Review and apply"]
    plan --> proof["Seller database and receipts"]
    day --> todo["Personal checklist"]
    todo --> proof
    lab["Practice hub /learn"] --> drills["Manual intake and other labs"]
    drills --> practice["Separate practice database"]
```

[Workday](../meetingos/workday.py) creates the seller view. Manual intake remains at `/meetings`. Follow [intake](../meetingos/intake.py) → [matching](../meetingos/matching.py) → [decision](../meetingos/seller.py) → [delivery](../meetingos/execution.py). A network boundary between delivery and CRM is simulated. Both sides share one local database. The optional Qwen lab cannot call the delivery service.

`make run` uses the saved workspace. [Rehearsal](../meetingos/showcase.py) supplies the same application with two disposable databases. Both run in one process and use the same migration chain. The separate [pilot design](company-pilot.md) describes the infrastructure needed to replace these local trust assumptions.

## Original Acme exercise

```mermaid
flowchart TB
    UI["Seller workspace<br/>HTML, CSS and JS"] --> API["FastAPI<br/>Local JSON commands"]
    CLI["Scripted demo<br/>Temporary database"] --> Flow
    API --> Flow["Workflow<br/>State and transactions"]
    Seed["Meridian fixtures<br/>CRM and meetings"] -->|Initial import| DB
    Flow --> Read["Read mock CRM<br/>Match and describe"]
    Read --> DB[("SQLAlchemy + Alembic<br/>SQLite or test PostgreSQL")]
    Flow --> Extract["Acme extraction fixture<br/>Pydantic candidates"]
    Extract --> Rules["Compare values<br/>Check evidence and policy"]
    Read --> Rules
    Rules --> Review["Review snapshot<br/>Exact evidence and values"]
    Review --> DB
    Flow -->|Human decision| Approval["Record selected fields<br/>or rejection reason"]
    Approval --> DB
    Flow -->|Separate execute request| Gate["Recheck approval and version<br/>Rebuild proposals"]
    Gate --> Write["Mock update + receipt<br/>and audit event"]
    Write -->|Single transaction| DB
    classDef trusted fill:#e0f4ef,stroke:#08776a,color:#0b413a
    classDef untrusted fill:#fff3db,stroke:#c89344,color:#583607
    class Flow,Rules,Gate,Write trusted
    class Seed,Extract untrusted
```

The FastAPI page and CLI use the same synchronous workflow. The CLI supplies an explicit scripted approval only in a fresh temporary database. The browser waits for a person. Both use the same mock adapter. Only the test harness starts a disposable PostgreSQL instance. The default app uses its own SQLite file.

## Sequence for an Acme review

```mermaid
sequenceDiagram
    autonumber
    actor Rep as Seller
    participant API as Workspace + API
    participant Flow as Workflow
    participant CRM as Mock CRM
    participant AI as Fixture + rules
    participant DB as Database
    Rep->>API: Open Acme review
    API->>Flow: Analyze M01
    Flow->>DB: Load dated transcript and lock meeting
    Flow->>CRM: Match Sarah and fetch O01
    CRM-->>Flow: Account, contact, values and version 1
    CRM-->>Flow: Field metadata and allowed stages
    Flow->>AI: Structured extraction from fixture
    AI->>AI: Compare with CRM and validate evidence
    AI-->>Flow: Three supported field changes
    Flow->>DB: Save review snapshot and proposed event
    Flow-->>API: Display differences, risks and citations
    Rep->>API: Approve chosen fields
    API->>Flow: Review ID and field names
    Flow->>Flow: Recheck exact proposal
    Flow->>DB: Save approval and approved event
    Rep->>API: Apply to mock CRM
    API->>Flow: Execute reviewed ID
    Flow->>CRM: Reload version, values and permissions
    Flow->>Flow: Verify policy and approval binding
    alt Changed or unauthorized
        Flow-->>API: Refuse, preserve newer data
    else Still valid
        Flow->>CRM: Conditional update of selected fields
        CRM->>DB: Change version 1 to 2
        Flow->>DB: Save receipt and executed event, commit together
        DB-->>Flow: Confirm commit
        Flow-->>API: Return receipt and history
    end
    Rep->>API: Replay M01
    API->>Flow: Analyze again
    Flow->>DB: Read saved outcome and audit history
    Flow-->>API: Return the original receipt if executed
```

## What to follow in the code

| Salesforce analogy | MeetingOS implementation | Why it matters |
| --- | --- | --- |
| Screen Flow | [api.py](../meetingos/api.py) and [workflow.py](../meetingos/workflow.py) | The server checks the current state on every command, even if a button is bypassed. |
| Lookup and field permissions | [crm.py](../meetingos/crm.py) | An exact participant email must agree with the selected opportunity's account and primary contact. A missing link blocks selection. |
| Validation rule | [planning.py](../meetingos/planning.py) | Only three named fields can pass. Evidence, value type, currency, allowed stage and updateability must agree. |
| Approval process | [workflow.py](../meetingos/workflow.py) | A stable review identifier covers meeting, customer, contact, opportunity version, old values and proposals. The decision also records the selected fields and simulated actor. |
| A single database transaction | [storage.py](../meetingos/storage.py) and [crm.py](../meetingos/crm.py) | Updating the opportunity, issuing a receipt and recording the event succeed together. A failure undoes all three. |

## State and recovery

A pending review can become approved or rejected. Unchecked fields are declined as part of a single decision. Approval leaves CRM untouched. Execution moves an approved review to executed. Rejection and execution are terminal. A changed open review returns a conflict instead of redisplaying stale proposals. A failed transaction can be retried after its cause is resolved. There is no refresh-and-reapprove flow yet.

The meeting row is the synchronization point, even before a review exists. SQLite reserves a writer at transaction start. PostgreSQL locks the parent row and reads the current review after acquiring it. The SQL update itself also requires a matching version, original values, currency, stage and write permission. Concurrent retries converge on one receipt. Closed reviews display their saved context even if live mock data changes.

**Trade-off.** One local transaction works because the mock record and receipt share a database. A network timeout after a remote write would leave an unknown outcome. A future integration needs a durable execution intent, reconciliation by a stable operation ID, bounded retries and a manual recovery path before attempting another write.

## Week 2 · Read-only lab

The system and sequence diagrams above describe the original opportunity review. This second path shares FastAPI and typed contracts. It never calls the approval state machine.

```mermaid
flowchart LR
    Input["Dated speaker turns"] --> Parse["Validate and number lines"]
    Parse --> Rules["English rules"]
    Parse --> Model["Private llama.cpp process"]
    Rules --> Draft["Typed mentions"]
    Model --> Draft
    Draft --> Check["Resolve evidence and values"]
    Check --> View["Lab results and cautions"]
    Draft --> Saved["Synthetic benchmark only"]
    Saved --> Score["Score predictions"]
    Labels["Separate labels"] --> Score
```

The offline scorer applies the same shared evidence checks when replaying the saved drafts. Pasted dialogue is never added to the benchmark. The lab summary quotes the first three distinct turns with accepted mentions. See the [step-by-step guide](week-2.md).

## Week 3 · opportunity matching

[Open the matching diagram](diagrams/matching.png) · [Walk through M03](week-3.md)

For stored meetings only, [the router](../meetingos/matching_api.py) invokes [the resolver](../meetingos/matching.py). Two reads serve different purposes. The rules pipeline shows CloseDate evidence. The CRM adapter checks the participant, account, primary contact relationship, trusted link if present, eligibility and metadata. Model output never supplies a deal ID.

For M03 the server reads order references and a synthetic reply from a separate source. It rechecks the candidate set and context inside the transaction, then persists clarification and confirmation in match_events. The saved choice cannot enter the M01 executor. Week 4 reads the verified record in a separate policy preview.

## Week 4 · a read-only recommendation engine

[Decision flow](diagrams/forecast.png) · [Guided exercise](week-4.md)

The [recommendation API](../meetingos/recommendation_api.py) accepts a saved meeting or the practice scenario. The [orchestrator](../meetingos/recommendations.py) reads one transaction, runs the deterministic extractor and reuses the current match check. It sends the verified deal and evidence to the [date policy](../meetingos/forecast.py). The policy is a pure function. All results contain reasons, while only eligible changes carry a proposal.

The in-memory practice store seeds the same synthetic fixtures and runs the Week 3 selection flow with a simulated seller. Saved meeting previews do not create matching events. Neither path persists recommendations. A policy assumption is scoped to the request. The Week 5 exercise uses separate synthetic evidence and a fixed local policy source.

## Week 5 · seller review and implementation practice

[Transition diagram](diagrams/seller.png) · [Exercise](week-5.md) · [Pilot design](company-pilot.md)

The [seller router](../meetingos/seller_api.py) calls [the review service](../meetingos/seller.py). It loads a synthetic follow-up and a policy on the server. The shared Week 4 comparator validates the target and proposals under the same transaction. Eligible corrections use the same rules. The server derives a field token from current context, revision and proposed state. Commands must match the token. Each accepted action appends one event. Replays of the latest identical request return current state. Stale requests and unverified proposals cannot authorize a new approval.

The calculator uses editable browser inputs. It collects no usage data. Decisions alone cannot write CRM or send mail. Week 1 retains its separate fixed approval lifecycle.

## Week 6 · recovery after a lost response

[Delivery sequence](diagrams/execution.png) · [Rehearse a failure](week-6.md)

The same [seller routes](../meetingos/seller_api.py) expose two commands for R01. [Execution](../meetingos/execution.py) commits the operation record before simulated delivery. The receiver revalidates the plan in a new transaction. It commits the Opportunity, optional Task and unique mock proof together. Reconciliation reads that proof in another transaction. A duplicate submission observes the existing result. A timeout stays unknown until checked.

The local sender and receiver deliberately share a database. Reconciliation locks the attempt before treating a missing receipt as safe to retry. A remote receiver needs its own duplicate controls and definitive evidence. The simulation has no external API or worker.

## Week 7 · One saved meeting

[Flow diagram](diagrams/workflow.png) · [Implementation walkthrough](week-7.md)

[Meeting intake](../meetingos/intake.py) validates the shared transcript contract, persists normalized turns and resolves candidates in one transaction. A separate command records the verified choice. The seller service reconstructs a linked view from the original meeting and audited confirmation. It rechecks current CRM state, reuses the existing field policy and consumes previously applied fields. A single operation history read serves both the review and its receipts. Execution still revalidates independently. Concurrent requests lock the meeting before resolving its target.

The existing database and server support the workflow without a new queue, migration or inference process. [The evaluation](../evaluations/workflow.py) exercises those services from outside the application and compares effects with separate labels.
