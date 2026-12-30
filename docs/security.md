# Boundaries of the local simulation

## Seller workspace

The local seller appears as Avery Brooks. The same fixed reviewer identity is used for the seller and practice exercises, with separate databases. This prevents practice writes from changing seller records. Both are reachable from the same local process. Neither has user authentication. Stored sources, decisions and completion times are plaintext. Draft edits live in the current tab. Copying places text on the system clipboard.

The [server feed](../data/workday.json) simulates invitation references. Seller commands cannot supply or override the order. Restricted cards omit transcript, decisions and action items while retaining the meeting header and pending operation reference for recovery. A shared deployment would need authorized reads, scoped event delivery and a retention policy for metadata as well as text.

## Local controls

Use synthetic data only. Start the server on 127.0.0.1. The fixed reviewer `demo-seller` represents one person for learning. Any local program with access to the service can act as that reviewer. Never expose it on a shared network or tunnel it to the internet.

| Risk | Implemented control | Remaining limit |
| --- | --- | --- |
| Wrong target | Verify unique email, account, contact relationship and eligibility. Validate links or require seller confirmation. M03 also needs a unique order match. | One mock user, one primary contact and synthetic order evidence. No multi-user sharing or authentication. |
| Instructions embedded in text | Static extraction for M01, quote and speaker checks, text-only DOM insertion and a server field allowlist. | The matcher treats the meeting text as untrusted. The simulation assumes the separate reference file is trustworthy. Week 2 includes one adversarial text example only. |
| Unauthorized change | Check mock write flags, stage, types, existing values and approval scope again in the transaction. | These flags stand in for actual Salesforce authorization. |
| Duplicate or partial local update | M01 replays a unique review. R01 uses an operation ID, conditional update, unique task key and atomic receiver receipt. | No guarantee for remote timeouts or different IDs representing one call. |
| Browser misuse | Local host check, same-origin browser POSTs, JSON-only bodies, no external scripts and a restrictive content policy. | There is no authentication, rate limit or production network isolation. |
| Sensitive history | Only fictional records. Operational logs contain action, status, replay or refusal code. Decisions store feedback locally. | SQLite history persists until the workspace is removed. The database contains plaintext synthetic data and user-entered reasons. No retention scheduler. |

The review and approval fingerprints detect changed payloads in the workflow. They are ordinary content digests. They do not authenticate people or defend against an administrator who controls the database. Successful state transitions persist in the audit table. Refusals are operational log entries only.

Before any external pilot, define authenticated roles and tenant boundaries, minimize retained text, enforce retention and deletion, protect credentials, validate live permissions and metadata, test recovery and introduce monitoring and a suspension control. A personal developer environment still needs explicit authorization. Never import employer data or secrets. Keep local environment files, virtual environments, logs and databases out of Git.

## Release review and retention

| Location | What stays | How to handle it |
| --- | --- | --- |
| Persistent workspace on 8023 | Plaintext transcripts, contact details, mock CRM, private notes, actions and proof in `.local/<workspace>.sqlite3` | Keep synthetic. Stop the server before archiving an entire workspace or retiring it. Inventory backups and SQLite sidecars too. There is no per-case erasure control. |
| Practice on 8024 | Temporary database, including any synthetic notes entered this session | Control-C and normal shutdown remove the temporary directory. A crash can leave files. Removal is not secure erasure. Browser history and screenshots are separate copies. |
| Source bundle | Fictional seed data, development labels, recorded model outputs and selected screenshots | Exclude environments, runtime data, tokens, model files and private notes. Inspect the archive before sharing. |

The release tests check the opening page, same-origin behavior, `no-store`, blocked framing and lack of a static database route. They exercise two fresh rehearsal lifecycles. A local host restriction does not identify a user. An allowed email suffix does not sanitize the transcript. This is a scope review, without a penetration test or compliance assessment.

**Company gate** · Require a data owner and a deletion drill. A corrected or withdrawn transcript should invalidate pending reviews. Remove the authorized test source and trace excerpts, queues, caches, indexes, exports and backup expiry under an agreed retention schedule. Keep minimal governed proof for completed actions. A data deletion request never silently reverses a CRM change. Review the actual controls with security and privacy owners before any live data use.

## Week 2 additions

The transcript lab uses local execution only. The adapter resolves configured paths, checks the model digest and starts a trusted local llama.cpp binary with no network listener or cloud credentials. A private temporary directory holds its Unix socket. One in-process lock limits simultaneous model sessions inside the app. Shutdown attempts graceful termination first. An unavailable runtime is reported to the caller.

The read-only extraction lab does not persist custom dialogue or print inference text in operational logs. The recorded evaluation includes only fictional, predefined transcripts and structured model outputs. The lab inserts text through DOM text nodes. The absence of write tools and database access in extraction is the safety boundary. A prompt is insufficient to enforce permissions. Both model attempts on M08 were rejected, but one case cannot establish injection resistance. Never load an untrusted executable or connect this local lab to real data.

## Week 4 · policy preview

Only the selected example and two forecast assumptions can enter the preview. Eligible records, original values, permissions and versions come from server reads. Practice uses a disposable in-memory database. Saved meeting comparisons read current evidence and matching decisions. A simulated checkbox cannot authorize any field change or verify a business rule. A future execution service must load an independently verified policy and revalidate the exact evidence, record, permissions and approved values. The Week 1 executor has no interface for accepting a preview.

## Week 5 · local decisions and feedback

The same synthetic reviewer can act on every case. The review token detects stale inputs and is not an authentication credential. Access is rechecked when a request arrives. The simulation cannot detect an unobserved change that reverts to the exact prior version and values. Real integrations need monotonically reliable revisions, verified identities, authoritative policy evidence, revocation handling and checks at execution.

Correction reasons, private rejection notes and questions persist as local plaintext for this demonstration. Only current clarification questions enter the draft. There is no outbound action. Use synthetic content only. The event table has uniqueness constraints and application-level append-only behavior. It is not tamper-proof. The pilot lab uses hypothetical figures and sends no tracking events.

## Week 6 · execution boundary

The operation ID identifies an exact plan. It grants no independent authority. The sender and receiver rebuild eligible changes and check task permission from a synthetic server fixture. A pending outcome blocks further decisions for R01. Attempt numbers protect against delayed deliveries. Only a local shared lock makes the negative check conclusive. Keep external actions disabled until outcome lookup, duplicate handling and access checks are proven in an authorized environment.

Operation history contains synthetic field values, timestamps, decisions by reference and receipt IDs. It is mutable application data. A production design needs tenant and actor isolation, restricted audit access, retention, monitoring and an authorized recovery path if a seller loses record access.

## Week 7 · Saved synthetic conversations

The Meetings page writes normalized turns and an email address to local plaintext SQLite. Use only synthetic dialogue and .example addresses. The suffix check does not inspect names, quoted text or their sensitivity. The separate transcript lab still does not store pasted dialogue. The single local reviewer can see saved history. The content ID detects repeat imports under the same conditions and cannot authenticate the participant.

A new meeting cannot supply its own target, policy or corrections. The server checks the selected opportunity and any required reference. The seller provides the independent reference in this simulation. All effects remain local. Before a shared pilot, define retention and removal, identity and sharing controls, source revision handling, audit access and a recovery owner.
