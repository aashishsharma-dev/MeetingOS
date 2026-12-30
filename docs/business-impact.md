# Measuring value without overstating savings

No seller time trial, operating cost or production adoption has been measured. The local tests measure technical behavior. Simulated audit timestamps include idle time and cannot stand in for active work.

## Illustrative capacity model

The following annual model uses planning assumptions. [Pilot lab](http://127.0.0.1:8023/pilot) separately models an editable meeting cohort, including source coverage, seller review and exception time. [The pilot guide](company-pilot.md) walks through the calculation. Neither is observed performance.

| Input | Starting assumption |
| --- | ---: |
| Sellers | 100 |
| Meetings per day per seller | 4 |
| Working days | 220 |
| Manual minutes per meeting | 12 |
| Assisted review minutes per meeting | 3 |
| Loaded hourly cost | $65 |

Annual volume is 100 × 4 × 220 = 88,000 meetings. Manual work is 17,600 hours. At complete adoption, with every assisted result usable, review takes 4,400 hours. The difference is **13,200 hours of potential capacity**, valued at **$858,000** at the assumed rate. No cash saving is established.

For a conservative sensitivity test, assume an unusable result adds three minutes of review before the full twelve minutes of manual work. Let A be adoption and U be the share of assisted meetings usable without a manual redo.

```text
recovered hours = 88,000 × A × (12 × U − 3) / 60
gross capacity value = recovered hours × 65
annual operating cost = fixed annual cost + 88,000 × A × cost per assisted meeting
net capacity value = gross capacity value − annual operating cost
```

At 60% adoption and 90% usability, the illustration yields 6,864 hours and $446,160 gross capacity. Actual costs are unknown. Include support time, infrastructure, inference, training and error remediation. Field precision alone cannot determine U.

## Measurement plan

Use paired tasks of similar difficulty, alternate the manual and assisted order and compare correctness before speed. Capture active review time, meeting-to-correct-update time, time to draft, missed commitments, duplicate and incorrect changes, correction reasons and exceptions. Record unique reviewers, repeat usage and adoption only once identities and an eligible-meeting denominator exist. Report sample size, medians and slowest cases. Record actual cost per correct meeting separately.
