# Matched decision changes

The [matrices](decision-transition-matrices.csv) include zero cells. Keys combine view,
role, mutation and contract within each intent, with equal subject, type and scope required.
[Details](decision-transition-details.csv) retain all verdict or justification class changes.
The [summary](decision-justification-summary.csv) counts located definitive decisions and
uses only the archived mutant structural labels or separate signed patch labels for correctness.
Structural baselines have no correctness scores. Right-side unknown counts include all rows.
The supplementary text checks remain separate. Equal verdicts can rest on different grounds.
Naive Union assumed absence on 43 bounded decisions with identical certificate-backed
verdicts. The proof references resolve in [support](../../completeness-v1/support.json).

On the 173 full mutant decisions, ECAC retained
31 correct and 3 incorrect
Naive Union verdicts. It abstained on 109 previously correct
and 14 previously incorrect decisions.
16 checks remained unknown. Fewer errors here reflect
abstention. Correctness among definitive verdicts can rise as overall effectiveness falls.

The full mutant loss difference ECAC minus Naive Union is
-9 × incorrect satisfaction cost -5 × incorrect violation cost +123 × unknown cost.
Equal error costs break even at 8.7857 times the unresolved cost in this corpus.
These are hypothetical costs. Witness-Only Union and ECAC agree on
2422/2422
structural checks across views. These repeated decisions share roles and mutations.
