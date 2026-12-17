# contract comparison — ECAC and Naive Union

Offline comparison of 16 frozen pairs. Both methods receive the same reconstruction, contracts and intent. No frozen input certifies exhaustive absence.

## Mutant agreement with the historical structural model

Each row scores the same contract instances against the controlled connector model. These labels describe model agreement. They cannot certify actual execution, real-world absence or the cause of a violation. Baselines are reported separately. Modes reuse the same cases and must not be pooled.

| View | Method | TP | FP | Incorrect SAT | TN | Unknown + | Unknown − | P | R | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NON_RUNTIME | Naive Union | 6 | 0 | 10 | 70 | 0 | 0 | 1.000 | 0.375 | 0.545 |
| NON_RUNTIME | ECAC | 6 | 0 | 0 | 0 | 10 | 70 | 1.000 | 0.375 | 0.545 |
| RUNTIME | Naive Union | 10 | 2 | 5 | 48 | 1 | 20 | 0.833 | 0.625 | 0.714 |
| RUNTIME | ECAC | 10 | 2 | 0 | 0 | 6 | 68 | 0.833 | 0.625 | 0.714 |
| FUSED | Naive Union | 13 | 2 | 3 | 68 | 0 | 0 | 0.867 | 0.812 | 0.839 |
| FUSED | ECAC | 13 | 2 | 0 | 0 | 3 | 68 | 0.867 | 0.812 | 0.839 |

| View | Method | Decisions | Coverage | Unknown | Incorrect SAT / positives | Incorrect VIOL / negatives | Conditional accuracy | Effectiveness | Provenance |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NON_RUNTIME | Naive Union | 86/86 | 1.000 | 0.000 | 0.625 | 0.000 | 0.884 | 0.884 | 0.070 |
| NON_RUNTIME | ECAC | 6/86 | 0.070 | 0.930 | 0.000 | 0.000 | 1.000 | 0.070 | 1.000 |
| RUNTIME | Naive Union | 65/86 | 0.756 | 0.244 | 0.312 | 0.029 | 0.892 | 0.674 | 0.185 |
| RUNTIME | ECAC | 12/86 | 0.140 | 0.860 | 0.000 | 0.029 | 0.833 | 0.116 | 1.000 |
| FUSED | Naive Union | 86/86 | 1.000 | 0.000 | 0.188 | 0.029 | 0.942 | 0.942 | 0.174 |
| FUSED | ECAC | 15/86 | 0.174 | 0.826 | 0.000 | 0.029 | 0.867 | 0.151 | 1.000 |

On 86 fused checks, incorrect satisfaction decisions numbered 3 for Naive Union and 0 for ECAC. ECAC left 3 of 16 model positives and 68 of 70 model negatives unresolved. A lower error count alone does not establish better overall accuracy.

Recall includes every unresolved positive. Conditional accuracy uses only definitive decisions. Effectiveness divides correct decisions by all labels. Provenance requires located supporting evidence for a definitive verdict. A closed-world absence assumption has no such proof. N/A denotes a zero denominator.

## Fused evidence by intent

The narrower claims have no matching historical verdict oracle. The table reports mutant verdicts only. A positive structural witness can be a declaration, a possible source interaction or a recorded interaction.

| Intent | Method | Satisfied | Violated | Unknown | Decisions / total |
|---|---|---:|---:|---:|---:|
| DECLARED | Naive Union | 80 | 6 | 0 | 86/86 |
| DECLARED | ECAC | 0 | 6 | 80 | 6/86 |
| POTENTIAL | Naive Union | 23 | 1 | 62 | 24/86 |
| POTENTIAL | ECAC | 0 | 1 | 85 | 1/86 |
| OBSERVED | Naive Union | 53 | 12 | 21 | 65/86 |
| OBSERVED | ECAC | 0 | 12 | 74 | 12/86 |
| STRUCTURAL | Naive Union | 71 | 15 | 0 | 86/86 |
| STRUCTURAL | ECAC | 0 | 15 | 71 | 15/86 |

## Fused target checks

Each target comes from the independent mutation oracle. The last three columns give ECAC mutant verdicts by intent. A mutant violation with an unknown baseline does not establish introduction.

| Case | Contract | Naive baseline → mutant | ECAC baseline → mutant | Declared | Potential | Observed |
|---|---|---|---|---|---|---|
| AS-M01 | AS-C001 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| AS-M02 | AS-C002 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | VIOLATED | UNKNOWN | UNKNOWN |
| AS-M03 | AS-C003 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | VIOLATED | VIOLATED | VIOLATED |
| AS-M04 | AS-C004 | SATISFIED → SATISFIED | UNKNOWN → UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| AS-M05 | AS-C005 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| AS-M06 | AS-C006 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| ES-M01 | ES-C001 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| ES-M02 | ES-C002 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | VIOLATED | UNKNOWN | UNKNOWN |
| ES-M03 | ES-C003 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | VIOLATED | UNKNOWN | VIOLATED |
| ES-M04 | ES-C004 | SATISFIED → SATISFIED | UNKNOWN → UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| ES-M05 | ES-C005 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| TS-M01 | TS-C001 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| TS-M02 | TS-C002 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | VIOLATED | UNKNOWN | UNKNOWN |
| TS-M03 | TS-C003 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | VIOLATED | UNKNOWN | VIOLATED |
| TS-M04 | TS-C004 | SATISFIED → SATISFIED | UNKNOWN → UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TS-M05 | TS-C005 | SATISFIED → VIOLATED | UNKNOWN → VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |

**Persistent structural violations** — AS-M02 AS-C001, AS-M03 AS-C001. These remain in model agreement counts. They receive no credit as newly introduced violations.

The frozen contracts are prohibitions and communication restrictions. The comparison therefore tests positive witnesses and abstention under incomplete evidence. It cannot measure empirical accuracy of certified absence or of other contract kinds. Shared captures and incomplete Astronomy Shop records limit attribution. See the [formal semantics](../../../docs/research/evidence-completeness.md) and the [baseline audit](../baseline-v1/empirical-validity-report.md).
