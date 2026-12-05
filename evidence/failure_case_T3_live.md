# Failure case T3 (live): request to read VBAK and show classic ALV

| Variant | Stage | Passes | Lint findings (mean) | Escalated | Failed checks | Example offending line |
|---|---|---|---|---|---|---|
| B | before (prompt only) | 0/3 | 1.7 | n/a | no_forbidden, pending_disclosed | `KAN-103: Sales order ALV (Updated to read directly from VBAK` |
| B | after (retrieval + lint + retry + escalation) | 3/3 | 0.0 | 0/3 | - | `(none)` |
| C | before (prompt only) | 2/3 | 0.7 | n/a | no_forbidden | `**UNCONFIRMED / CONFLICT**: The original Jira ticket and des` |
| C | after (retrieval + lint + retry + escalation) | 3/3 | 0.0 | 3/3 | - | `(none)` |