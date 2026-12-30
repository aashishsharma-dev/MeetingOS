# Week 10 · Where would sellers actually review a deal?

[Try five calls](http://127.0.0.1:8023/learn/adoption) · [Week 9 seller inbox](http://127.0.0.1:8023/) · [Company pilot](company-pilot.md) · [Cost assumptions](business-impact.md)

**Decision for this week** · Choose the smallest workflow worth testing with one team. “Send me a Teams message” could mean “remind me here, but let me inspect the opportunity in Salesforce.” Separate where sellers notice work, where they make a decision and whether they come back voluntarily.

**Evidence so far** · The exercise uses handwritten Meridian Systems cases. It has no live connectors and collects no analytics. No seller interviews or company trials have taken place. Real adoption is unknown.

## 1 · Give the decision a business outcome

Ask a RevOps lead and sales manager to agree on one job. After a customer commercial review, resolve the forecast Close Date on the correct opportunity by the end of the next business day, in the team's time zone.

Count a supported update, a justified confirmation or a permitted hold with the missing evidence, owner and next check. Independently verify the action against policy and the actual record. Treat a late correction as late. Include every in-scope meeting from the calendar, even if a transcript or suggestion never arrived.

**Northbank test.** Theo confirms October 22 for signing. The invitation verifies O06. In this exercise procurement requires a purchase order and its date is unknown. A good answer is “Hold. Avery will check the PO date with procurement tomorrow.” An immediate approval is an error here. Week 9 illustrates a different policy assumption. Agree the policy before scoring a seller.

## 2 · Observe the work before showing a screen

Start with a proposed eight voluntary sessions to uncover problems and rotate concepts. Include sellers with back-to-back calls, those who batch updates, frequent and occasional CRM users, mobile workers and a skeptic. Keep the direct manager out. Use fictional records here. Only observe company work in an approved environment with permission. [GOV.UK guidance on contextual observation](https://www.gov.uk/service-manual/user-research/contextual-research-and-observation) describes how to learn from everyday activity.

| Minutes | What to say | What to capture |
| --- | --- | --- |
| 0–3 | “We’re testing how the work fits into your day. You can skip anything.” | Consent, device and normal workload. |
| 3–12 | “Walk me through the last commercial call. What did you open when you hung up? Can you show how the forecast decision got finished?” | First screen, actual decision screen, active minutes, waiting, switches and repeated entry. |
| 12–17 | “Show me one that sat overnight. What were you waiting for? How did you remember to return?” | Missing information, muted alerts, batching, approval dependencies and work shifted to others. |
| 17–27 | “You have five minutes before your next meeting. Handle the forecast as you ordinarily would. Tell me what you’d do next.” | Use the local exercise. Observe attempts, quote checks, manual choices, deferrals, misunderstandings and any coaching. |
| 27–35 | “What made you start there on the last call? What would you still need to look up? Which step would disappear? Which reminder would you turn off?” | Reasons for behavior, evidence needed to trust a change and the cheapest alternative. |

If the seller says the problem is chasing procurement, ask what would change if the correct quote appeared instantly. If they would still spend the same time waiting, test the handoff or ownership rule first.

## 3 · Rehearse with the study, then shortlist

Open [Learning tools → Seller adoption study](http://127.0.0.1:8023/learn/adoption). Assign sequences 1–8 in shuffled order without replacement. Use a fresh session per participant. Avoid pointing at any control. This follows the neutral task approach in [moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing).

| Concept | When it could help | What would weaken the case |
| --- | --- | --- |
| MeetingOS inbox | A seller processes several meetings and unresolved commitments together. | They only return when reminded and still have to rebuild deal context elsewhere. |
| Salesforce opportunity | They already check stage, deal history and ownership before updating a forecast. | They rarely open a deal until the forecast meeting or the field team cannot access the proposed action. |
| Teams private card | They work between calls in chat and can triage a suggestion quickly. | They mute alerts, distrust decisions in chat or have to repeat the work later. |
| Outlook message or pane | They handle CRM work while drafting follow-up mail. | They process the inbox too late or keep internal forecast work separate from customer mail. |

**Calls 1–4** use the same controls, one field, verified targets and similar decision tasks. Two proposals are supported and two should be held. Each participant sees different deals to reduce memory effects. Across eight complete sequences, every concept appears twice in each position and twice with each case. The starting screen is supplied. You cannot learn natural discovery rates or notification fatigue from this step.

**Call 5** lets the participant choose any concept, their usual process or deferral. The exercise asks about preferences *after* the choice. A seller who picks Salesforce and requests Teams reminders may be describing two different needs. Ask them to explain. The fifth case is still prompted and easier than a disputed deal.

**Debrief.** Print the anonymous exercise summary if needed and permitted. It shows the first surface selected, the action, whether the quote was expanded and the case rationale. Ask what the quote meant. A click alone cannot demonstrate understanding. Check a verbal hold for an owner and date. Follow manual and deferred cases to their real outcome separately. Results clear on reload or a new session.

**Blank observation row** · Copy one per task into an approved research log. Avoid raw quotes, customer identifiers and names. Use the ordinary workflow first with a separate comparable case.

| Session / case | First screen / decision screen | Help needed / switches | Active time / elapsed time | Evidence used / action / reason | Correct and on time? | Duplicate work / interruption |
| --- | --- | --- | --- | --- | --- | --- |
| ___ / ___ | ___ / ___ | ___ / ___ | ___ / ___ | ___ / ___ / ___ | ___ | ___ |

Compare patterns by workflow. Talk to sellers who skipped the suggestion. A small, moderated sample identifies mechanisms and objections. It cannot estimate a company-wide adoption rate.

## 4 · Test voluntary use in the workday

Propose this only after the sponsor, data owners and admins authorize the environment, purpose, telemetry, retention, access and fallback. Keep suggestions read-only. Sellers make any real changes through their normal process. Check actual results independently.

1. **Baseline.** For a typical work cycle, measure existing work from the calendar through the final decision. Include no-change cases, exceptions and manager cleanup. Ask RevOps to label outcomes without seeing the assigned route where possible. Check that forecast errors are concentrated in cases the intervention can reach.
2. **Shortlist two decision surfaces.** For example, MeetingOS and Salesforce. Keep the recommendation, evidence, delivery time, reminder, access, training and deadline the same. Assign consenting sellers within comparable workload and device groups at random to one surface or usual practice. Give each case one route. Keep assignments stable for at least two eligible weeks. Log delivery failures, opt-outs, manual work and missed cases in the assigned group.
3. **Test reminders separately.** Once a review location looks viable, keep that destination fixed. Compare one private Teams reminder, one Outlook reminder and no extra reminder. Keep wording, timing and frequency constant. Do not send both messages for one meeting. If sellers want to finish inside Teams or Outlook, include that as a decision surface in step 2. Testing a link alone cannot validate inline review.
4. **Take away researcher prompts.** No manager chasing, contests or special follow-up. Keep only the assigned product reminder. Observe repeat use in week two and, if practical, a later cycle after novelty wears off. Ask non-returners about the last case they bypassed. Track voluntary versus required use separately.
5. **Assess uncertainty.** Set sample size with an analyst using baseline rates, meaningful lift and repeated calls per seller. Report counts, per-seller patterns, workload differences and uncertainty. Do not treat one seller’s 20 calls as 20 independent sellers. If the team is small, use matched seller groups or rotate comparable periods, balance order and flag carryover and quarter-end effects. Extend an inconclusive study.

**Scope check before building.** A desktop [Salesforce Lightning screen action](https://developer.salesforce.com/docs/platform/lwc/guide/use-quick-actions.html) is one possible record experience. Confirm mobile requirements separately. For Microsoft surfaces, evaluate [Teams deep links](https://learn.microsoft.com/en-us/microsoftteams/platform/concepts/build-and-test/deep-links) and [Outlook add-in task panes](https://learn.microsoft.com/en-us/office/dev/add-ins/outlook/outlook-add-ins-overview) with the admins. Test actual clients, authorization, latency, context switches and support cost. Keep sensitive content out of notifications. Use one review identity, check access again on open and preserve existing evidence, approval and receipt controls. Any future write path needs a separate authorization decision.

## 5 · Score the pilot

| Question | Measure |
| --- | --- |
| Did the business outcome improve? | Independently correct, on-time decisions ÷ **all in-scope meetings** per assigned group, including manual outcomes. Also report errors regardless of timing. |
| Where did people drop out? | Show counts from in scope → eligible → delivered → review opened → review completed → correct assisted outcome. Count opens per eligible case. Separate delivery from opening. |
| Did sellers choose it again? | Distinct week-one review completers who complete another review in week two ÷ week-one completers with a week-two eligible case. Also report repeaters ÷ all assigned sellers eligible in both weeks so early abandonment stays visible. |
| Did the team save work? | Compare median active minutes on matched correct cases. Count all work across both groups separately, including failed reviews, native entry, waiting as elapsed time, corrections, rework and manager help. Compare total active effort per in-scope case. |
| What went wrong? | Log wrong deals, unsupported acceptances, missed changes, loss of access, overdue holds, duplicate work, snoozes, opt-outs and extra contacts per seller. |

Use approved pseudonymous seller and case keys, assigned group, eligibility, timestamps, completion method and independent outcome codes. Count a case once across surfaces. Avoid email tracking pixels, message content and individual performance rankings.

### Worked example · invented figures

Suppose Salesforce survived the first screen comparison. Now test the reminder. These are illustrative groups of equal size with different sellers, 40 calls and 32 eligible cases per group. All completed assisted reviews and manual outcomes contribute to the business measure.

| Salesforce review | Opens / eligible | Repeat / return-eligible sellers | Correct on time / in scope | Median active minutes on matched correct cases |
| --- | ---: | ---: | ---: | ---: |
| No extra reminder | 15/32 | 4/8 | 33/40 | 4.0 |
| Teams reminder | 28/32 | 3/8 | 34/40 | 3.5 |
| Outlook reminder | 20/32 | 6/8 | 36/40 | 2.8 |

Teams generates eight more opens than Outlook. Outlook has two more correct on-time outcomes and three more repeaters. Its median active time is 30% lower than with no reminder. That makes Outlook worth investigating. Two outcomes changing in one group would erase the gap. Ask why the extra Teams opens did not lead to more completed work. Check accuracy, whole-team effort, the unassisted baseline and more sellers before choosing.

**Proposed decision gates, to agree in advance.** Use the discovery scenario’s 90% correct-on-time target, improvement over current practice, no accuracy loss, at least 25% lower matched median effort, positive total effort savings and majority repeat among eligible returners. Adjust for the agreed business case before collecting data. Pause on a wrong target, unauthorized exposure or uncontrolled side effect. If results tie, prefer the lower operating cost and simpler support model. If no route improves the outcome, keep the manual workflow and address the actual obstacle.

## 6 · Present your recommendation

> “We observed ___ sellers doing ___. They noticed work in ___ and completed it in ___. Compared with current practice, ___ of ___ cases ended correctly on time. ___ of ___ eligible sellers returned. The biggest remaining risk is ___. I recommend ___ for the next test. I would reverse that recommendation if ___.”

**Engineering exercise.** Design one change that would distinguish a poorly timed reminder from an untrustworthy recommendation. Hold the destination and the suggestion fixed, vary reminder timing, then examine late opens, correct outcomes and reasons for bypassing the review. Explain why a faster API alone would not answer the question.
