# Mock Salesforce contract

There is no Salesforce network client, login, token or external write. IDs such as O01 are local aliases. Meridian Systems is fictional. The mock models one seller and one simplified opportunity record type.

| API concept | Local representation | Rule |
| --- | --- | --- |
| Account and Contact | `accounts`, `contacts` | Exact participant email plus a consistent account and contact lookup. |
| Opportunity | `opportunities` | Verify an existing meeting link or collect evidence and a seller choice. The M01 executor still requires a trusted link. |
| Amount | `amount` and `currency` | Whole units, nonnegative, matching currency, confirmed evidence. |
| CloseDate | `close_date` | Week 1 accepts a labeled target in the fixed Acme demo. Week 4 requires a verified signature date on or after the meeting and a qualifying forecast policy in the preview. |
| Budget_Confirmed__c | `budget_confirmed` | Fictional checkbox. The Week 4 preview requires explicit budget approval. Contract value sign-off alone is insufficient. |
| StageName | `stage` | Preserve the existing allowed value. Both closed stages stop this workflow. |
| Field describe | `field_metadata` | Check field type and updateability against an independent allowlist. Margin is never a write target. |
| Record access and freshness | `writable` and integer `version` | Recheck immediately before execution. The version counter belongs to the mock. |
| Task | `tasks` | Six seeded tasks. R01 offers one optional internal follow-up with a separate mock create permission, stable ID and open-task check. |

## Week 3 · reads and access

[Follow the SOQL examples](week-3.md) for a contact lookup and a semi-join through OpportunityContactRole. The mock stores one primary contact on each opportunity. The order references in [matching.json](../data/matching.json) are illustrative. Verify the actual order relationship, custom fields, uniqueness scope and version strategy in any future org.

The adapter's `describe()` reads the local field metadata table. The selector checks StageName against the allowed picklist and presents the type and updateability check for CloseDate separately. An opportunity can be open while a particular field is read-only. The simple writable flag cannot express Salesforce's [object, field and sharing controls](https://developer.salesforce.com/docs/platform/apex-dev/references/apex-dev/apex-security-sharing-chapter.html). A real integration must limit both the records and fields it reads under the effective user and recheck access before any proposed change.

## Proposed OAuth architecture

The local app has no OAuth code or credentials. For a future authorized pilot, use a server-side [Salesforce web server flow](https://help.salesforce.com/s/articleView?id=sf.remoteaccess_oauth_web_server_flow.htm&language=en_US&type=5). The seller signs in with Salesforce and grants access. The backend verifies the callback against the initiating session, exchanges the authorization code for a token, and calls Salesforce as the consenting user. Keep credentials and tokens out of the browser UI, prompts, logs and Git. Bind the session to its org and user. On revoked access, stop and require authorization again. Granting API access does not approve a specific record update.

## Developer Edition gate

After explicit permission, begin with an isolated personal organization and synthetic records. Verify current Salesforce documentation then. Design a supported user-delegated OAuth flow, store tokens outside the repository, start read-only and test record visibility, field access, record types and picklists under the actual user. Build a read adapter first. Handle missing fields, throttling and expired credentials explicitly.

A future write adapter requires its own approval, conditional update strategy, limits, audit and reconciliation for uncertain outcomes. Never let a model compose unrestricted queries or choose an arbitrary record to write. Production and employer systems are outside this project.

## Week 6 · lost responses

The [receiver simulation](../meetingos/execution.py) uses a local lock and a durable proof keyed by operation ID. A remote Salesforce call cannot share that lock. In an authorized pilot, document receiver-side uniqueness, atomic proof, conditional writes, downstream effects and support ownership. [Work through the Salesforce design choices](week-6.md#5--design-for-a-company).
