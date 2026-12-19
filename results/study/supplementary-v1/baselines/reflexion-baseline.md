# Reflexion Model-inspired structural baseline

[Graph counts](reflexion-comparison.csv) use the canonical role relation sets already
exported in per-mutation.csv. Exact directed typed identities map only between named
reference nodes. Convergence is the intersection, divergence the observed difference
and absence the reference difference. Unmapped endpoints remain separate. Both
differences reconcile with the archived graph deltas. Repeated baselines count by role.

References are partial. Extra edges alone cannot establish violations. Missing observations
cannot demonstrate nonexistence. The [eligibility ledger](reflexion-eligibility.csv)
projects discrepancies onto explicit required and forbidden triples compatible with the
model. This closed-world scoring convention assumes satisfaction of unobserved prohibitions
and violation of unseen requirements. Compound and quantified policies are excluded.

All methods share 108/173 mutant checks and 21/33
mutations with every target eligible. Hits also require the original structural edit score
and newly violated targets. Metrics in [summary](../summary.json) retain model negatives.

| Method | Hits | Definitive | Correct violations | Incorrect satisfaction | Incorrect violation |
|---|---:|---:|---:|---:|---:|
| Reflexion Model-inspired structural baseline | 15 | 108 | 17 | 4 | 2 |
| Naive Union | 15 | 108 | 17 | 4 | 2 |
| ECAC | 15 | 31 | 15 | 1 | 2 |

The projection matches Naive Union on 108/108 mutant verdicts. On explicit triples with
mapped endpoints and no missing nodes the closed-world rules are redundant. This limited
comparison gives no independent performance ranking or replication of the original method.
