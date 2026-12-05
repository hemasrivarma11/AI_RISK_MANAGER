# Scoring methodology, version 1.0

This scoring method is an internal decision-support default. It is not a legal standard, certification, or statistical estimate of harm.

## Control values

| Answer | Risk value |
| --- | ---: |
| Yes | 0.00 |
| Partial | 0.50 |
| Unknown | 0.75 |
| No | 1.00 |
| Not applicable | Excluded, with a recorded reason |

Evidence multipliers are 1.00 for Reviewed, 1.10 for Provided-unverified, and 1.20 for Not provided. For each answered applicable control, `adjusted risk = min(1, answer risk × evidence multiplier)`.

## Domain and inherent scores

Each domain score is `100 × sum(control weight × adjusted risk) / sum(control weights)` for applicable answered controls. A domain with only Not applicable responses is Not Assessed. Unanswered controls are reported separately and reduce the completeness indicator.

Portfolio weights are Security 20%, Privacy 18%, Reliability 16%, Safety and Human Oversight 16%, Fairness 12%, Governance 10%, and Transparency 8%. The inherent score is the weighted mean over assessed domains only. Full precision is retained for calculations; the displayed score is rounded to one decimal place.

| Score | Severity |
| ---: | --- |
| 0–19.9 | Low |
| 20–39.9 | Moderate |
| 40–59.9 | High |
| 60–79.9 | Very High |
| 80–100 | Critical |

Impact and likelihood are each rated from 1 to 5. Their product is displayed on a separate 1–25 scale and is not blended into the 0–100 score.

## Residual score and confidence

Planned and In Progress mitigations do not reduce residual risk. A reduction is counted only when an Admin marks a mitigation Implemented and records a verification reference and justification. Effectiveness is human-entered from 0% to 80%. Reduction is limited to the associated finding's weighted contribution and the remaining domain score.

Confidence is a completeness indicator: `0.6 × (answered applicable controls / applicable controls) + 0.4 × (reviewed evidence items / answered applicable controls)`. High is at least 0.80, Medium is 0.50–0.79, and Low is below 0.50. It is not statistical certainty.

## Questionnaire

The current bank contains 42 controls, six in each of seven domains. Question IDs are stable within the current bank. Changes to question wording, answer values, or aggregation should be versioned and tested before use with real assessments.
