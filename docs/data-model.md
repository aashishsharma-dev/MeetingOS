# Data model · revision 0005_followups

[Open the earlier ER image](diagrams/relationships.png) · [Original tables](../meetingos/schema_v1.py) · [Match history](../meetingos/schema_v2.py) · [Seller history](../meetingos/schema_v3.py) · [Execution records](../meetingos/schema_v4.py) · [Personal actions](../meetingos/schema_v5.py) · [Additive migration](../migrations/versions/0005_followups.py)

```mermaid
erDiagram
    ACCOUNTS ||--o{ CONTACTS : employs
    CONTACTS ||--o{ OPPORTUNITIES : represents
    OPPORTUNITIES ||--o{ TASKS : tracks
    OPPORTUNITIES o|--o{ MEETINGS : concerns
    MEETINGS ||--o| REVIEWS : produces
    MEETINGS ||--o{ MATCH_EVENTS : logs
    MEETINGS ||--o{ COMPLETED_FOLLOWUPS : tracks
    COMPLETED_FOLLOWUPS {
        string actor PK
        string case_id PK,FK
        int line PK
        string at
    }
    OPPORTUNITIES o|--o{ MATCH_EVENTS : chosen
    OPPORTUNITIES ||--o{ REVIEWS : targets
    OPPORTUNITIES ||--o{ SELLER_EVENTS : reviewed
    OPPORTUNITIES ||--o{ OPERATIONS : targets
    OPERATIONS ||..o| MOCK_COMMITS : correlates
    TASKS o|--o| MOCK_COMMITS : includes
    REVIEWS ||--o| DECISIONS : receives
    REVIEWS ||--o| RECEIPTS : completes
    REVIEWS ||--|{ EVENTS : records
    ACCOUNTS {
        string id PK
        string name
        string domain
    }
    CONTACTS {
        string id PK
        string account_id FK
        string email UK
        string name
    }
    OPPORTUNITIES {
        string id PK
        string account_id FK
        string contact_id FK
        string name
        int amount
        string currency
        string close_date
        boolean budget_confirmed
        string stage
        string owner
        int version
        boolean writable
    }
    TASKS {
        string id PK
        string opportunity_id FK
        string subject
        string due_date
        string status
    }
    FIELD_METADATA {
        string field PK
        string label
        string type
        boolean updateable
        boolean required
        json picklist
    }
    MEETINGS {
        string id PK
        string title
        string date
        string timezone
        string contact_email
        string opportunity_id FK
        json lines
    }
    MATCH_EVENTS {
        int id PK
        string meeting_id FK
        string context_id
        string kind
        string actor
        string at
        string opportunity_id FK
        int record_version
        string reason
        json evidence
    }
    SELLER_EVENTS {
        int id PK
        string case_id
        string opportunity_id FK
        string field
        string action
        string state
        int revision
        int record_version
        string context_id
        string command_id UK
        string actor
        string at
        json snapshot
    }
    OPERATIONS {
        string id PK
        string case_id
        string actor
        string opportunity_id FK
        string status
        int attempt
        json plan
        json history
        json receipt
    }
    MOCK_COMMITS {
        string id PK
        string at
        string receipt_id
        string task_id FK, UK
        int after_version
    }
    REVIEWS {
        string id PK
        string meeting_id FK, UK
        string opportunity_id FK
        int record_version
        string status
        json changes
        json snapshot
    }
    DECISIONS {
        string review_id PK, FK
        string actor
        string at
        string outcome
        json fields
        string reason
        string fingerprint
    }
    RECEIPTS {
        string id PK
        string review_id FK, UK
        string applied_at
        string fingerprint
        int version_before
        int version_after
        json result
    }
    EVENTS {
        int id PK
        string review_id FK
        string actor
        string kind
        string at
    }
```

## Read the model like Salesforce

An account has contacts. An opportunity stores both an account and a primary contact. A composite foreign key makes those two values agree with the same contact record. A contact may represent several opportunities. A meeting can arrive without a deal reference. Its email is input to matching, so it is intentionally free of a contact foreign key.

Field metadata is independent, like a simplified object describe response. The policy looks up entries by API name and checks the code allowlist. The five entries include restricted margin and a read-only stage. Required record properties are checked by the typed contract and non-null columns. Dynamic validation of arbitrary required fields or record types is future work.

The CRM fixtures contain five accounts, ten contacts, ten opportunities and six historical or open tasks. The five meeting scenarios are in [meetings.json](../data/meetings.json). M03 lacks a target and M05 contains conflicting dates. All five are in [Deal matching](week-3.md). The original approval and execution workflow handles only M01. The independent Week 5 case [R01](../data/seller_review.json) is a synthetic follow-up outside the five meetings. Order references and the simulated reply come from [a separate fixture](../data/matching.json).

## Week 9 · Personal completion

The [five ended meetings](../data/workday.json) reuse Week 7 intake and bound decisions in a separate seller database. The immutable meeting and source line identify the extracted action. Completing it adds one row per actor. Reopening removes the row. Activity displays current completions, so this list is not a permanent audit of personal checkboxes. CRM task delivery still requires its own approved plan. The same schema upgrades both files and leaves earlier practice rows intact.

## The audit chain

**Seller events** record per-field decisions for R01. The local fixture supplies case_id. Each row references a real mock opportunity and stores the CRM version, actor, case, field, state, command and evidence snapshot. A unique case, field and revision tuple enforces one event per revision. The command identifier protects the latest retry. The snapshot retains the cited proposed change and the seller's edited value separately. A historical approval can be superseded. Only the server can compute current eligibility from the live context.

**Operations** store the R01 plan, actor, attempt, current status and transition history. Only applied operations include a local receipt. **Mock commits** use the same operation ID as a primary key at the receiver. The dashed line shows logical correlation across the simulated boundary. No foreign key binds the two stores. A commit can be present while the sender still reports unknown. Its optional task ID is unique. See [the timeout exercise](week-6.md).

**Match events** record a clarification and an optional confirmation independently of the approval workflow. A unique combination of meeting, context and event kind prevents duplicate decisions. The context depends on the reviewer, meeting, account, contact, eligible deals, versions, metadata and any simulated reply. A confirmation requires a deal ID and version. Evidence stores reference IDs and candidate versions. The app shows only the current context and flags older history on an unlinked review. A match never overwrites the meeting link.

- **Review** owns one proposed change set per meeting. Each proposed field stores original and proposed typed values, risk, uncertainty, explanation, line, speaker and excerpt. Its snapshot preserves the initial account, opportunity and transcript.
- **Decision** has at most one row per review. Its selected names refer to immutable proposals. Full rejection records a reason. Individual omission can be reconstructed from the proposal and selection.
- **Receipt** has a unique review reference and a check that version increases by exactly one. The resulting record is frozen for historical replay. Its fingerprint links the selected action to the decision.
- **Events** records successful transitions in insertion order. A retry reads these entries without adding a second execution event. The application never edits an event. There is no tamper-proof storage guarantee.

## Storage choices

Dates are validated as calendar dates and stored as ISO strings. Audit times are UTC with an offset. Meeting zones use IANA names. Whole currency units keep this fixture easy to inspect. Before accepting fractional amounts, choose an exact decimal representation with currency-specific precision. Avoid binary floating point for money.

Lookups and uniqueness stay relational. Variable-length excerpts, proposals and snapshots use JSON on SQLite and JSONB on PostgreSQL. Normalize change items when per-field editing, reporting or multiple revisions warrant it. One review per stable source ID protects M01 replay. This does not deduplicate arbitrary uploads under new IDs.

Startup runs Alembic and imports seed data only on an empty workspace. Run `.venv/bin/python -m alembic current` after starting the app. Keep the v1 schema frozen, add a new migration for changes and test upgrades in a separate workspace. Use a different workspace name to rehearse again without deleting history.

## Week 7 · Reuse of the existing tables

Saved transcripts have an N-prefixed content identifier in `meetings`. The stored opportunity reference stays empty. One seller confirmation in `match_events` supplies the approved target relationship at read time. The meeting lock serializes confirmations. For these imports, `seller_events.case_id` and `operations.case_id` use that meeting ID by convention. The relationship is enforced by application logic because the older R01 fixture also uses these tables. The same registered operation and proof support replay. No schema change was required.
