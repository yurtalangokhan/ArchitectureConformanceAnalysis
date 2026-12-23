# Bounded declaration comparison

Matched 76 of 76 assessment identities. Unmatched 0. Independent inspections complete for 76 of 76 independent assessments.

The table gives satisfied / violated / unknown and the definitive fraction. Each row uses the matched denominator. Subjects and roles overlap. The distinct row collapses identical semantic queries.

| Group | n | Queries | IEDC | ECAC without certificates | ECAC with certificates |
|---|---:|---:|---|---|---|
| all | 76 | 39 | 69 / 7 / 0 (76/76) | 29 / 4 / 43 (33/76) | 69 / 7 / 0 (76/76) |
| astronomy-shop | 30 | 15 | 27 / 3 / 0 (30/30) | 9 / 2 / 19 (11/30) | 27 / 3 / 0 (30/30) |
| eshop | 24 | 12 | 22 / 2 / 0 (24/24) | 11 / 1 / 12 (12/24) | 22 / 2 / 0 (24/24) |
| teastore | 22 | 12 | 20 / 2 / 0 (22/22) | 9 / 1 / 12 (10/22) | 20 / 2 / 0 (22/22) |
| baseline | 38 | 8 | 38 / 0 / 0 (38/38) | 16 / 0 / 22 (16/38) | 38 / 0 / 0 (38/38) |
| mutant | 38 | 38 | 31 / 7 / 0 (38/38) | 13 / 4 / 21 (17/38) | 31 / 7 / 0 (38/38) |
| distinct | 39 | 39 | 32 / 7 / 0 (39/39) | 13 / 4 / 22 (17/39) | 32 / 7 / 0 (39/39) |

## Agreement with IEDC

Each 'only' column counts decisions where the other method abstained. A zero denominator means the rate is undefined.

| Group | ECAC | Exact | Jointly definitive agreement | Opposite decisions | ECAC only | IEDC only | Both unknown | Kappa |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| all | without | 33/76 | 33/33 | 0 | 0 | 43 | 0 | n/a |
| all | with | 76/76 | 76/76 | 0 | 0 | 0 | 0 | n/a |
| astronomy-shop | without | 11/30 | 11/11 | 0 | 0 | 19 | 0 | n/a |
| astronomy-shop | with | 30/30 | 30/30 | 0 | 0 | 0 | 0 | n/a |
| eshop | without | 12/24 | 12/12 | 0 | 0 | 12 | 0 | n/a |
| eshop | with | 24/24 | 24/24 | 0 | 0 | 0 | 0 | n/a |
| teastore | without | 10/22 | 10/10 | 0 | 0 | 12 | 0 | n/a |
| teastore | with | 22/22 | 22/22 | 0 | 0 | 0 | 0 | n/a |
| baseline | without | 16/38 | 16/16 | 0 | 0 | 22 | 0 | n/a |
| baseline | with | 38/38 | 38/38 | 0 | 0 | 0 | 0 | n/a |
| mutant | without | 17/38 | 17/17 | 0 | 0 | 21 | 0 | n/a |
| mutant | with | 38/38 | 38/38 | 0 | 0 | 0 | 0 | n/a |
| distinct | without | 17/39 | 17/17 | 0 | 0 | 22 | 0 | 0.20334262 |
| distinct | with | 39/39 | 39/39 | 0 | 0 | 0 | 0 | 1.0 |

Kappa is descriptive only for distinct queries with varying ratings on both sides. Repeated cases and shared inputs preclude independent-sample inference. No method is treated as ground truth. These are declaration decisions only.

See disagreements.csv for all 43 rows with any unequal verdicts, including abstentions. See unmatched-assessments.csv for failed joins. The JSON also includes ECAC against ECAC. The matrix contains all nine cells per pair.

## Distinct query exceptions

None.
