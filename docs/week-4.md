# Week 4 · Should October 1 become the Close Date?

[Open the practice example](http://127.0.0.1:8023/recommend) · [View saved M03](http://127.0.0.1:8023/recommend?meeting=M03) · [See the decision flow](diagrams/forecast.png)

**Start with a decision.** On June 15, Theo tells you that legal has confirmed October 1 for signing. The opportunity currently shows September 15. Can you defend moving the forecast into the next calendar quarter?

Your first step is to ask which business event defines expected close. If the team uses final signature, check whether both parties expect to sign on that date and whether any other condition must be satisfied. A team that requires a purchase order needs the expected receipt date. Leaving September 15 in place while you ask still means the forecast needs attention.

Salesforce describes Close Date as the planned close of the opportunity. It can affect which period includes the deal, depending on forecast category and the forecasting setup. See [Salesforce Opportunity Fields](https://help.salesforce.com/s/articleView?id=opp_fields.htm&language=en_US&type=5) and [why Salesforce requires a Close Date](https://help.salesforce.com/s/articleView?id=000392275&language=en_US&type=1). The milestone choices below are teaching assumptions for fictional Meridian Systems. A real team would establish its own policy with Sales Operations.

## 1 · Reproduce the business problem

From the MeetingOS folder run `make run` if the server is stopped. Open **Recommendations**. The default example runs the Week 3 order lookup and simulates a seller confirming the uniquely matching opportunity in memory. Each request discards that practice database.

![Northbank example with a confirmed date and an unknown forecast rule](recommendations.png)

- **Record** · Northbank Foods, Retail Portal Rollout, O06, version 1. The order reply NB-1078 identifies the deal.
- **Evidence** · Theo Okafor, line 1. “Legal confirmed October 1, 2027 for signing the rollout contract.”
- **Forecast** · September 15, 2027 on a USD 126,000 deal still in Qualification. Ask the owner why a deal approaching signature remains at this stage.
- **Missing fact** · Does October 1 represent the last milestone the team needs in order to close? The order number answers a different question.

For the persistent path use [Deal matching](http://127.0.0.1:8023/resolve?meeting=M03). If the order reply is hidden, open **Show simulated reply**. Verify NB-1078, select O06 and choose **Confirm match** only when ready. That saves a local matching decision. **Check recommendations** then opens the same rules against your saved data. A pending, stale or invalid match blocks the field comparison.

## 2 · Define a typed input and output

Open [forecast.py](../meetingos/forecast.py). The business rule is a small Pydantic model called `ForecastPolicy`. It carries a milestone and a boolean representing the final-signature assumption. The default is unknown. The API accepts no record ID override, suggested field value or approval flag.

Think of `Forecast` as the output of a Salesforce subflow. Its status, evidence, reasoning steps and next action explain the decision to the reviewer. Only the `review` branch contains a proposed [Change](../meetingos/domain.py).

| Outcome | Meaning | Next action |
| --- | --- | --- |
| blocked | Identity, eligibility or access failed | Resolve that failure first |
| clarify | A business fact is missing or conflicting | Ask a specific question |
| withhold | The evidence cannot support this change | Retain the current value and seek better evidence |
| unchanged | The valid date already equals the field | Suppress a duplicate proposal |
| review | A change passes the simulated rules | Verify it with the owner and obtain approval separately |

The distinction matters to an API consumer. A rendered signing date can appear in the evidence even when `proposal` is null. A downstream tool should never treat every extracted date as an instruction.

## 3 · Build the comparison from current records

Trace `preview()` in [recommendations.py](../meetingos/recommendations.py) as you would trace a Flow interview.

1. **Get Records** · Load the stored meeting in a transaction. Run Week 2's deterministic extractor once and retain the exact speaker, quote and line.
2. **Decision** · Rebuild the Week 3 contact, account and opportunity match. A trusted linked deal or current seller confirmation is required. A permission or version change can invalidate a previously confirmed match.
3. **Field check** · Verify the selected deal is open and writable. Verify CloseDate metadata separately. If the field is missing, read-only or incorrectly typed, stop.
4. **Evidence check** · Require one consistent, explicit calendar date, a matching speaker and supported contract-signing wording. Block rejected date literals and reconcile contradictions before comparing values. Dates are evaluated relative to the meeting's local calendar date.
5. **Formula** · Compute `(reported_date - existing_date).days`. Zero means no change. Here the result is **+16 days**, from calendar Q3 into calendar Q4 of 2027. Changing the date could shift the period for the USD 126,000 opportunity. Forecast inclusion, probability and revenue recognition require their own analysis.

The mock labels a calendar-quarter crossing high risk and other date moves medium risk. Compare year and quarter together so Q3 2027 and Q3 2028 differ. A production rule would use the organization's fiscal periods. No stage change follows from a forecast change.

## 4 · Implement the policy branches

The function `decide_date()` in [forecast.py](../meetingos/forecast.py) receives data and returns a decision. It performs no database writes. Each check can stop the process with a reason. The following simplified Python sketch begins after the earlier identity, access, evidence and comparison checks.

```python
if milestone == "unknown":
    return "clarify"
if milestone == "purchase_order":
    return "withhold"
if open_conditions or not final_signature_verified:
    return "clarify"
return "review"
```

Try all four scenarios with the same transcript. Notice that the October 1 quote stays fixed.

| In the practice screen | Expected result | Why |
| --- | --- | --- |
| Keep **Unknown** | Clarify | The forecast event has yet to be defined |
| Choose **Purchase order** | Withhold | No receipt date appears in the meeting |
| Choose **Contract signing**, leave the box clear | Clarify | Finality and other dependencies remain uncertain |
| Check the assumption under **Contract signing** | Propose for seller review | This scenario assumes final signature is sufficient |

The checkbox explores a hypothetical. It provides no proof from legal and saves no policy configuration. A detected dependency such as a pending finance approval still stops this path. A production system would need trusted, record-specific evidence of the applicable policy and outstanding conditions.

![Review proposal with a high-risk calendar quarter change and seller approval requirement](forecast-review.png)

## 5 · Inspect the result and test it

In another terminal, run the following from the project folder.

```bash
make recommend-demo
.venv/bin/python -m pytest -q tests/test_recommendations.py
curl -fsS 'http://127.0.0.1:8023/api/recommendations/practice?milestone=signing&final=true' | python3 -m json.tool
```

The first command runs the four cases with an isolated in-memory store. The second tests the rules. The last reads a preview from the running server. Inspect `forecast.proposal`. Look for the target version, old and proposed values, witness and quote, explanation, validation, risk, uncertainty and approval requirement. Try the same request with `?milestone=purchase_order` and confirm the proposal disappears.

This preview cannot be sent into the Week 1 executor. Its controls cannot save approvals, create tasks or modify CRM records. A future approval path must bind a real verified policy and the reviewed evidence to the exact target and version, then repeat validation before execution.

## 6 · Challenge the rule

| Saved example | Check independently |
| --- | --- |
| [M01 · Acme](http://127.0.0.1:8023/recommend?meeting=M01) | September 30 is a target with an inferred year. The dollar symbol is ambiguous. A CFO-approved contract value alone cannot establish the budget checkbox. The SOC 2 request points to Friday, June 18 by inference. Ask which Tuesday the customer meant. |
| [M02 · Toronto](http://127.0.0.1:8023/recommend?meeting=M02) | CAD 95,000 is conditional on finance approval. Preserve the quote. |
| [M04 · Kestrel](http://127.0.0.1:8023/recommend?meeting=M04) | The original deal is closed. Review an amendment independently. |
| [M05 · Juniper](http://127.0.0.1:8023/recommend?meeting=M05) | July 7 and July 12 conflict. The checklist request may duplicate open task T06. |

Week 1's fixed Acme fixture intentionally allows a labeled target with caveats to demonstrate the approval lifecycle. This Week 4 policy requires an explicit, confirmed date and a qualifying forecast rule. The two paths have separate purposes and permissions.

**Five-minute engineering exercise** · Predict what happens when the CRM date is already July 31 and the meeting explicitly confirms that same date. Then predict what happens when the customer confirms August 1 but adds “Finance approval is pending.” Run the tests below and inspect the assertions in [test_recommendations.py](../tests/test_recommendations.py).

```bash
.venv/bin/python -m pytest -v tests/test_recommendations.py -k 'unusable_date or open_condition'
```

**Check your answer** · The first comparison produces `unchanged`. The second needs clarification even if a final-signature assumption is selected. Neither produces an update.

**Trade-off** · These rules are easy to trace and repeat. The narrow English patterns can miss paraphrases and overreact to a mention of a purchase order that has already been received. Open-task detection uses a literal subject match. Week 4 uses saved synthetic meetings and mock permissions. Qwen has no role in authorization or policy.


## Decision flow

```mermaid
flowchart TD
    A["Saved meeting and exact evidence"] --> B{"Verified open deal and field access?"}
    B -->|No| C["Block comparison"]
    B -->|Yes| D{"One supported signing date?"}
    D -->|No| E["Withhold or reconcile evidence"]
    D -->|Yes| F{"Different from CloseDate?"}
    F -->|No| G["No change"]
    F -->|Yes| H{"Forecast milestone"}
    H -->|Unknown| I["Ask Sales Operations"]
    H -->|Purchase order| J["Request expected receipt date"]
    H -->|Signing| K{"Final signature and conditions clear?"}
    K -->|No| L["Clarify dependencies"]
    K -->|Yes| M["Assess timing risk and propose for review"]
    M --> N["Stop before approval or execution"]
```
