# Week 2 · From a sentence to a reviewable fact

**Question for the seller** · A customer says they might spend CAD 95,000. How can we keep that information without accidentally changing the forecast?

Start the app with `make run` and open the [transcript lab](http://127.0.0.1:8023/extract). Set aside about 25 minutes. Use only synthetic examples. The lab works independently of the Week 1 mock opportunity.

![The lab shows a dated transcript, seven rule matches and highlighted evidence for the close target](lab.png)

## 1 · Give every statement an address

Open **M02 · Toronto pilot budget options**. Select **Amount**. Locate Sofia Chen on line 2. The source says “If finance approves the extra shifts, we might be able to spend CAD 95,000.”

[Transcript and parse_turns](../meetingos/extraction/contracts.py) validate an ISO meeting date, an IANA time zone and one `Speaker: dialogue` turn per line. The parser splits only on the first colon so a time or quotation inside a sentence survives. Blank lines consume a line number. The speaker name comes from the transcript, without audio verification.

Think of a Salesforce lookup. A claim needs a reliable way back to its evidence. Here the address is a physical line plus a range in the trimmed dialogue. The first character counts as zero and the end is exclusive. A speaker label alone could point to several turns.

**Verify** · Insert a blank line above Sofia and run the rules again. The evidence should move to line 3 without changing the amount.

## 2 · Decide what a provider can say

A Pydantic model is the contract, similar to defining an object and picklists. Both providers return a list of small claims. For the original Toronto example, the deterministic draft includes this item.

```json
{"line": 2, "field": "Amount", "kind": "hypothetical", "span": "CAD 95,000"}
```

The field answers “what is being discussed?” The kind answers “how certain or binding is it?” A span is the literal source text. `*` means the full speaker turn for an Action or Budget. A valid JSON object can still describe the wrong deal or misunderstand a speaker. The server checks the source afterward. There is no opportunity ID, actor, approval flag or write tool in this contract.

[Inspect the five fields and seven claim types](../meetingos/extraction/contracts.py). The distinction between an Action request and an Action commitment is especially important for a seller.

## 3 · Build an explainable baseline

Read [classify and extract](../meetingos/extraction/rules.py). A deterministic rule gives the same answer for the same input. Picture a Flow decision element with ordered conditions. A conditional clause or negation gets checked before a positive approval word. A signing date and a task due date have different meanings, even when the text uses the same date.

Run `make baseline` to execute the rules over all ten transcripts and score the new run. It writes to `.local/benchmark`. The original comparison stays intact.

**Trade-off** · Explicit rules are fast, testable and narrow. In M09, “got the green light” falls outside the approval vocabulary. The amount is identified but remains ambiguous. A rule that matched every mention of “green” would introduce new mistakes.

## 4 · Let Qwen try the same job

Choose **M09** and click **Compare with Qwen**. The results switch between providers. The first live call includes local model setup and may take tens of seconds. The [saved benchmark](http://127.0.0.1:8023/extract#benchmark) works without weights.

[The model adapter](../meetingos/extraction/qwen.py) launches a short-lived llama.cpp process over a private Unix socket. [Prompt v1](../meetingos/extraction/prompts/v1.txt) defines the task and includes one unrelated formatting example. The user message contains only the meeting date, time zone and numbered turns. The server supplies a JSON grammar, Pydantic checks the response and a failed model request is reported explicitly.

Think of the interface as an invocable action with a narrow return type. The model can interpret natural language. It cannot choose or execute a CRM action. The app makes one inference request per transcript. There is no agent planning loop.

## 5 · Check evidence before using a value

Open **M01**. Run the rules. Select the amount, the forecast date and the two due-date rows. [Grounding](../meetingos/extraction/pipeline.py) retrieves the speaker from the numbered line and rejects unsupported or repeated literals. [Value readers](../meetingos/extraction/values.py) then interpret the text using the meeting's local calendar.

| Transcript | Representation | Reason |
| --- | --- | --- |
| $350,000 | 350000 with currency unset | The symbol alone does not distinguish USD from CAD. Week 1 also had the USD opportunity for context. |
| September 30 | 2027-09-30, target | The year comes from the June meeting. A target leaves the stage unchanged. |
| Friday | 2027-06-18, request | Use the upcoming weekday. There is no promise to send a document. |
| next Tuesday | Unresolved | A person must clarify the intended week. |

The supplied date is already local. The zone is validated and passed to Qwen. No clock conversion is performed. Invalid calendar dates are excluded. Conflicting values such as M05 remain visible. The summary quotes the first three distinct turns with accepted mentions. It can omit context or repeat a mistake that survived validation.

**Verify** · In M01, change “Friday” to “next Tuesday.” Compare the missing resolved date with the retained words. The lab cannot create an appointment.

## 6 · Evaluate before changing the product

Open **Benchmark**, then compare **M02** and **M09**. The recorded run separates correct matches, misses, extra claims and items excluded by validation. On M02, Qwen misattributed the amount and marked the budget confirmed. On M09, it understood the informal approval and commitment that the rules missed.

The [full report](week-2-evaluation.md) explains why the result supports using rules first and keeping Qwen optional. A better next experiment would ask the model to classify just one uncertain phrase, then score that policy on fresh cases.

## One exercise · Separate a request from a promise

Allow 10 minutes. Paste these two synthetic turns, set the meeting to Monday, June 14, 2027 in America/New_York and predict the four rows before running the rules.

```text
Morgan: Could you send the contract by Friday?
Ari: I will send the contract by Friday.
```

Both dates should resolve to June 18. Only Ari commits to doing the work. Change “I will” to “I might” and run again. Explain why the commitment disappeared. Try Qwen on the same pair. Record one difference or agreement.

For a coding follow-up, add this paired example to [the extraction tests](../tests/test_extraction.py) and assert each field, line and kind. Keep the original benchmark labels fixed.
