# Local HTTP contract

Run `make run`. The base URL is `http://127.0.0.1:8023`. [OpenAPI JSON](http://127.0.0.1:8023/openapi.json) is generated from the actual types. The app serves its own assets. Hosted documentation scripts are disabled.

## Seller workspace

[Workday](../meetingos/workday.py) reads a server-owned synthetic feed. The API uses a separate seller database. Every successful command returns an updated snapshot. Use the `id` of a returned meeting as `{key}`. Extra fields, including trial failure modes, are rejected. Handle a stale or unavailable case by refreshing the snapshot.

| Method and path | Body and effect |
| --- | --- |
| GET /api/workday | Seller name and five meeting cards with accessible follow-ups, evidence, match or review, and unresolved save references. |
| POST /api/workday/{key}/confirm | `opportunity_id` and `revision`. The server provides the invitation order. |
| POST /api/workday/{key}/decide | Current field `token`, `field`, `action` and any required `value` or `note`. Saves a field decision. |
| POST /api/workday/{key}/apply | Offered plan `id` and, for a permitted retry, `retry_attempt`. No direct record patch. |
| POST /api/workday/{key}/check | Unconfirmed operation `id` and `attempt`. Check existing delivery. |
| POST /api/workday/{key}/followup | Source `line` and boolean `completed`. Update only the personal checklist. |

## Pages and original Acme exercise

| Method and path | JSON body | Effect |
| --- | --- | --- |
| GET / | — | Open the seller inbox. |
| GET /learn | — | List separate practice exercises. |
| GET /learn/adoption | — | Serve a browser-only five-call exercise. It has no data endpoint. |
| GET /meetings | — | Open the transcript exercise and saved practice cases. |
| GET /acme | — | Load the original M01 exercise. Its script requests fixture analysis. |
| GET /health | — | Verify M01 is present and report storage, CRM and extractor modes. |
| POST /api/demo/analyze | `{}` | Prepare one review or read its existing state. |
| POST /api/reviews/{key}/approve | `{"fields":["Amount","CloseDate"]}` | Approve exactly these proposals. Omitted fields are declined. |
| POST /api/reviews/{key}/reject | `{"reason":"Waiting for a signed quote"}` | Close a pending review with a reason of 1–250 characters. |
| POST /api/reviews/{key}/execute | `{}` | Apply an approved subset once or return the existing simulated receipt. |

Use the returned `id` as `{key}`. Every successful Acme POST returns the review, including status, meeting lines, account, opportunity, changes, selected fields, events and nullable receipt. A replay marks `replayed` true. Candidate values, actor, record and version are never accepted as write parameters.

```bash
curl -fsS http://127.0.0.1:8023/health
curl -fsS http://127.0.0.1:8023/api/demo/analyze \
  -H 'Content-Type: application/json' -d '{}' | python3 -m json.tool
```

The second command can create a pending review. It cannot approve or execute. Use the browser for the human decision. If a response is lost, analyze again to inspect state before retrying. Repeating an approval is refused. Repeating a completed execution returns its original receipt.

| Code | Interpretation |
| --- | --- |
| 400 or 403 | Invalid host, cross-origin request or read-only opportunity. |
| 404 | Unknown review ID. |
| 409 | Invalid state, changed context, failed matching or unsupported review. Check the underlying reason. |
| 415 or 422 | Use JSON and the documented shape. Duplicate fields and extra keys are rejected. |

A stale open review requires a fresh decision workflow. That refresh UI is pending. Use a new synthetic workspace to rehearse again without overwriting the original.

## Week 2 · lab requests

`GET /extract` opens the lab. `GET /api/extraction/examples` exposes ten synthetic input examples and whether the local files are configured. `GET /api/extraction/benchmark` serves recorded development scores. In v0.8 the health endpoint reports `rules` for Meetings. The separate Acme review still uses a fixture. The temporary rehearsal server uses the same API on port 8024.

```bash
curl -fsS http://127.0.0.1:8023/api/extraction/rules \
  -H 'Content-Type: application/json' \
  -d '{"date":"2027-06-14","timezone":"America/New_York","text":"Morgan: Could you send the agreement by Friday?"}' \
  | python3 -m json.tool
```

Use `POST /api/extraction/qwen` with the same body for live local inference. Both return method, elapsed milliseconds, accepted mentions, rejected mentions with reasons, warnings, an extractive summary and a token count when available. Web timing includes model setup and teardown. No current lab endpoint accepts a CRM target or an approval.

Input limits are 20 physical lines, 2,400 characters total, a 70-character speaker and 600 characters per utterance. Blank lines keep their position. Use an ISO date and IANA time zone. A malformed body returns 422. A busy, missing or unsuccessful Qwen runtime returns 503. A returned draft can still contain rejected items. Offsets count Unicode characters in the stripped speaker text and exclude the final index.

## Week 3 · deal matching

[Open the exercise](http://127.0.0.1:8023/resolve?meeting=M03). A meeting ID must belong to the five stored synthetic examples. The selection API never accepts pasted dialogue, seller identity, field updates or a browser-supplied order number.

| Method and path | Input | Result |
| --- | --- | --- |
| GET /resolve | Optional `?meeting=M03` | Deal matching page |
| GET /api/matches | — | Stored meeting IDs and titles |
| GET /api/matches/{meeting_id} | — | Current identity, evidence, eligible deals, status, target and decision history |
| POST /api/matches/{meeting_id}/clarify | `{"revision":"<current revision>"}` | Record and reveal a simulated follow-up, where available |
| POST /api/matches/{meeting_id}/confirm | `{"revision":"<latest revision>","opportunity_id":"O06","reason":"Legal confirmed order NB-1078."}` | Check the current evidence and save the local seller decision |

Use the opaque revision returned with the current response. Opening the follow-up changes the revision. Each decision is scoped to the matching context. Identical retries return the saved outcome. A seller must provide a reason of 4–240 characters. A cached client cannot override a verified meeting link. The local design does not provide user authentication.

A GET can succeed with `status` equal to `blocked`, `ambiguous` or `needs_confirmation` and no target. `linked` means an existing reference passed validation. `confirmed` means a local selection was recorded. Neither result approves any CRM update. On POST expect 403 for an out-of-scope choice, 409 for a stale or conflicting decision and 422 for an invalid payload. Unknown meetings return 404.

## Week 4 · recommendations

`GET /recommend` opens the isolated practice scenario. `GET /recommend?meeting=M03` opens the saved match. The page reads the existing meeting list. A change of scenario resets the assumed policy.

| Read | Example |
| --- | --- |
| Initial practice decision | `GET /api/recommendations/practice` |
| Final-signature hypothesis | `GET /api/recommendations/practice?milestone=signing&final=true` |
| Purchase order hypothesis | `GET /api/recommendations/practice?milestone=purchase_order` |
| Saved meeting with a conflict | `GET /api/recommendations/M05` |

Allowed milestone values are `unknown`, `signing` and `purchase_order`. The boolean `final` defaults to false. Only signing accepts true. Invalid or duplicate parameters, record overrides and field values return 422. An unknown meeting returns 404. The recommendation route accepts GET only.

The response includes the effective assumptions, practice flag, inspected deal when eligible, forecast checks, original evidence, financial comparisons and follow-up observations. Only a field decision with `status=review` contains a proposed Change. Its validation refers to this simulated policy and its approval requirement is always true. There is no review ID, approval endpoint or execution capability for this output.

## Week 5 · seller decisions and the pilot calculator

`GET /seller` displays the synthetic R01 follow-up. `GET /api/seller` rebuilds the current context and returns eligible items, history, excluded fields and the local draft. `GET /pilot` serves an independent, browser-only calculator. Its inputs are temporary planning assumptions.

`POST /api/seller/decide` takes a single field, its current opaque token and one action. Every response returns the current workspace. Use the browser to practice decisions. The following are example shapes only.

| Action | Additional fields | Effect |
| --- | --- | --- |
| approve | None | Approve the exact eligible pending field |
| edit | Typed value, note, optional use_reply | Record a new decision revision. A simulated reply must match the server's evidence exactly. |
| reject | Private note | Exclude this change |
| clarify | Customer-facing question in note | Hold this change and include the question in an unsent draft |
| reopen | None | Reconsider a rejection or question without restoring approval |

Allowed field names are `CloseDate`, `Amount` and `Budget_Confirmed__c`. Use an ISO date string, a positive whole currency amount up to nine digits or a boolean respectively. Notes require 4–320 characters. Do not submit a target, actor, CRM version, source quote or field value for approval. Any such data must come from the trusted local context.

A conflicting token returns 409. Reload before reviewing again. Invalid inputs return 422, an unavailable source returns 503 and a blocked target can return 403. The latest identical retry does not append a second event. The token has no execution capability.

## Week 6 · R01 controlled execution

The seller workspace now includes `plans` and `operations`. Each plan covers all currently approved fields. The optional second plan also includes one explicitly selected task. No plans are available during an unknown outcome. Use the complete server-issued plan ID, never the shortened display prefix.

| POST path | Accepted input | Behavior |
| --- | --- | --- |
| `/api/seller/execute` | `id`, optional `mode`, optional `retry_attempt` | First submission persists intent. A replay returns the existing operation. A retry needs the current retryable attempt number and a still-valid plan. |
| `/api/seller/reconcile` | `id` and positive `attempt` | Verify destination proof under lock. In this mock only, disable an uncommitted attempt before allowing another. A stale check returns current state. |

`mode` is a simulation control. It defaults to `normal`. Other values are `timeout_before`, `timeout_after` and `task_failure` (requires task). Both routes return an operation with plan, status, attempt, history and optional receipt. An HTTP 200 can contain `unknown`, `retryable`, `blocked` or `applied`. Only the last has a verified receipt. Invalid bodies return 422, unknown checks 404 and obsolete plan submissions 409. Reload the workspace after a command or interrupted response.

## Week 7 · Saved transcript workflow

Start at `/meetings`. Use only fictional content. Saved turns persist locally. The older `/extract` page remains a separate, read-only comparison.

| HTTP request | Input and effect |
| --- | --- |
| GET /api/meetings | Synthetic contact suggestions, saved meeting headers and unresolved operation references for this local reviewer. |
| POST /api/meetings | Supply `title`, `contact_email` ending in .example, `date`, `timezone` and `text`. Same normalized content with another title returns the existing meeting. A fresh case returns an ID, rule findings and current candidates. |
| GET /api/meetings/{key} | Return a saved match screen or the already confirmed target. |
| POST /api/meetings/{key}/confirm | Send current `revision`, `opportunity_id` and, when needed, `order_ref`. Reject a conflicting reference, stale candidate or second target. |
| GET /api/seller?meeting={key} | Rebuild eligible proposals, explanations and receipts from the confirmed case. |
| POST /api/seller/decide?meeting={key} | Decide one field using its token. A token for another meeting cannot authorize this action. |
| POST /api/seller/execute or /reconcile | Add `case_id` with the same saved meeting key to the Week 6 body. The operation ID and actor must match that case. |

Omitting meeting context retains the R01 exercise. Unknown sources return 404, invalid bodies 422 and an unconfirmed match 409. A saved match is never the same as approval. New uploads stay outside the older M01–M05 matching lesson.
