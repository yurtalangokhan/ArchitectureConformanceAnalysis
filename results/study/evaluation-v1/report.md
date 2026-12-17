# ArchitectureDrift | Empirical evaluation

**Paired evaluation v1** · [Master suite](../../../cases/study/evaluation-v1/master-suite.yaml) · [Protocol](../../../cases/study/evaluation-v1/protocol.yaml) · [Definitions and assumptions](../../../cases/study/evaluation-v1/method.md) · [LaTeX tables](tables.tex) · [CSV tables](tables/)

The two methods detected **18/33 mutations (54.5%)** with all evidence families. Naive Union and ECAC respectively returned incorrect satisfaction on 10/35 and 1/35 expected violations. Decision coverage was 157/173 (90.8%) and 34/173 (19.7%).

## Study population and audit

The [catalog](mutation-catalog.csv) identifies pins, patches, oracles, contract documents and references. The [review ledger](ground-truth-review.csv) separates design checks from execution evidence. The [inventory](evidence-inventory.csv) covers 66 primary role records backed by 49 distinct OTLP file contents. There are 16 distinct baseline contents. Shared captures receive identical trace masks.

The [attempt ledger](acquisition-attempts.csv) covers the prior extension campaigns. Of 42 attempts, 12 were invalid and retain exclusion reasons. The valid records comprise 7 baselines, 17 primary mutants and 6 extra executions. The [operations record](acquisition-notes.json) retains retries, processing issues and control limitations. The earlier cohort entered by frozen replay only. Historical execution checks of uneven strength are flagged in the inventory. Blank checks are unavailable. [Original pooled results](../../real-experiments/master/) remain separate.

## RQ1 · Agreement with controlled labels

The primary profile uses expanded source analysis. Both methods use the same admissible evidence, graph and structural contract intent per role. The endpoint requires every expected edit and every targeted violation newly observed relative to that mutation's own baseline. The reference column counts mutants meeting all target verdicts irrespective of baseline. P/R/F1 use micro counts. S, D and R denote source, deployment and runtime. A dash indicates an undefined ratio.

| View | Method | Paired | Rate | Reference | Edit P/R/F1 | Contract P/R/F1 |
| --- | --- | --- | --- | --- | --- | --- |
| S | Naive Union | 1/33 | 3.0% | 1/33 | 0.500/0.029/0.056 | 1.000/0.029/0.056 |
| S | ECAC | 1/33 | 3.0% | 1/33 | 0.500/0.029/0.056 | 1.000/0.029/0.056 |
| D | Naive Union | 10/33 | 30.3% | 13/33 | 0.833/0.294/0.435 | 0.737/0.400/0.519 |
| D | ECAC | 10/33 | 30.3% | 10/33 | 0.833/0.294/0.435 | 1.000/0.286/0.444 |
| R | Naive Union | 11/33 | 33.3% | 12/33 | 0.647/0.324/0.431 | 0.571/0.343/0.429 |
| R | ECAC | 11/33 | 33.3% | 11/33 | 0.647/0.324/0.431 | 0.846/0.314/0.458 |
| S+D | Naive Union | 10/33 | 30.3% | 12/33 | 0.833/0.294/0.435 | 0.722/0.371/0.491 |
| S+D | ECAC | 10/33 | 30.3% | 10/33 | 0.833/0.294/0.435 | 1.000/0.286/0.444 |
| S+R | Naive Union | 11/33 | 33.3% | 12/33 | 0.786/0.324/0.458 | 0.667/0.343/0.453 |
| S+R | ECAC | 11/33 | 33.3% | 11/33 | 0.786/0.324/0.458 | 0.846/0.314/0.458 |
| D+R | Naive Union | 18/33 | 54.5% | 21/33 | 0.857/0.529/0.655 | 0.759/0.629/0.688 |
| D+R | ECAC | 18/33 | 54.5% | 18/33 | 0.857/0.529/0.655 | 0.900/0.514/0.655 |
| Full | Naive Union | 18/33 | 54.5% | 20/33 | 0.857/0.529/0.655 | 0.750/0.600/0.667 |
| Full | ECAC | 18/33 | 54.5% | 18/33 | 0.857/0.529/0.655 | 0.900/0.514/0.655 |

There are 34 expected edits. Comparing the observed mutant with the partial design reference gives 18/854/16 TP/FP/FN. Comparing with its observed baseline gives 18/3/16. Many reference discrepancies predate the intervention. The unexpected paired additions remain in the scores. ES-M05 newly exposes event-bus publication that [the reference review](../../../cases/study/reference-review.yaml) traces to existing code. TS-M07 and TS-M08 expose calls to `db`, distinct from the modeled database relation. These observations do not establish introductions.

| View | Method | Definite | Unknown | False SAT | False VIOL | Located |
| --- | --- | --- | --- | --- | --- | --- |
| S | Naive Union | 81/173 | 53.2% | 15/35 (42.9%) | 0/138 (0.0%) | 11/81 |
| S | ECAC | 11/173 | 93.6% | 1/35 (2.9%) | 0/138 (0.0%) | 11/11 |
| D | Naive Union | 157/173 | 9.2% | 17/35 (48.6%) | 5/138 (3.6%) | 23/157 |
| D | ECAC | 23/173 | 86.7% | 0/35 (0.0%) | 0/138 (0.0%) | 23/23 |
| R | Naive Union | 107/173 | 38.2% | 12/35 (34.3%) | 9/138 (6.5%) | 13/107 |
| R | ECAC | 13/173 | 92.5% | 0/35 (0.0%) | 2/138 (1.4%) | 13/13 |
| S+D | Naive Union | 157/173 | 9.2% | 18/35 (51.4%) | 5/138 (3.6%) | 24/157 |
| S+D | ECAC | 24/173 | 86.1% | 1/35 (2.9%) | 0/138 (0.0%) | 24/24 |
| S+R | Naive Union | 127/173 | 26.6% | 15/35 (42.9%) | 6/138 (4.3%) | 23/127 |
| S+R | ECAC | 23/173 | 86.7% | 1/35 (2.9%) | 2/138 (1.4%) | 23/23 |
| D+R | Naive Union | 157/173 | 9.2% | 9/35 (25.7%) | 7/138 (5.1%) | 33/157 |
| D+R | ECAC | 33/173 | 80.9% | 0/35 (0.0%) | 2/138 (1.4%) | 33/33 |
| Full | Naive Union | 157/173 | 9.2% | 10/35 (28.6%) | 7/138 (5.1%) | 34/157 |
| Full | ECAC | 34/173 | 80.3% | 1/35 (2.9%) | 2/138 (1.4%) | 34/34 |

The 173 mutant checks include 35 model positives and 138 model negatives. False SAT uses all positives and false VIOL uses all negatives. UNKNOWN on a positive counts against recall. Provenance divides definitive decisions with located supporting evidence by all definitive decisions. Read error rates alongside coverage. ECAC leaves more checks unresolved and has lower contract recall. Its remaining incorrect satisfaction is ES-M06. Source evidence still supports the webhook client while the AppHost binding is removed. The declaration-specific verdict is UNKNOWN. Both ECAC false violations are AS-C001, already observed at baseline in AS-M02 and AS-M03.

### Full view by system and contract type

| System | Method | Paired | Confirmed | Edit P/R/F1 | Contract P/R/F1 | Definite |
| --- | --- | --- | --- | --- | --- | --- |
| astronomy-shop | Naive Union | 7/11 | 4 | 1.000/0.583/0.737 | 0.800/0.727/0.762 | 61/61 |
| eshop | Naive Union | 5/11 | 3 | 0.833/0.455/0.588 | 0.545/0.500/0.522 | 55/61 |
| teastore | Naive Union | 6/11 | 3 | 0.750/0.545/0.632 | 1.000/0.583/0.737 | 41/51 |
| astronomy-shop | ECAC | 7/11 | 4 | 1.000/0.583/0.737 | 0.778/0.636/0.700 | 13/61 |
| eshop | ECAC | 5/11 | 3 | 0.833/0.455/0.588 | 1.000/0.417/0.588 | 11/61 |
| teastore | ECAC | 6/11 | 3 | 0.750/0.545/0.632 | 1.000/0.500/0.667 | 10/51 |

| Type | Method | Paired | TP/FP/FN | Contract P/R/F1 | Definite |
| --- | --- | --- | --- | --- | --- |
| Communication Mode | Naive Union | 2/4 | 2/0/2 | 1.000/0.500/0.667 | 22/22 |
| Forbidden Relation | Naive Union | 15/18 | 15/2/3 | 0.882/0.833/0.857 | 92/92 |
| Communication Mode | ECAC | 2/4 | 2/0/2 | 1.000/0.500/0.667 | 2/22 |
| Forbidden Relation | ECAC | 15/18 | 15/2/3 | 0.882/0.833/0.857 | 17/92 |
| Exposure | Naive Union | 0/3 | 0/0/3 | -/0.000/0.000 | 10/16 |
| Mediation | Naive Union | 1/3 | 2/5/1 | 0.286/0.667/0.400 | 11/16 |
| Required Relation | Naive Union | 0/3 | 2/0/1 | 1.000/0.667/0.800 | 16/16 |
| Exposure | ECAC | 0/3 | 0/0/3 | -/0.000/0.000 | 0/16 |
| Mediation | ECAC | 1/3 | 1/0/2 | 1.000/0.333/0.500 | 1/16 |
| Required Relation | ECAC | 0/3 | 0/0/3 | -/0.000/0.000 | 14/16 |
| Resource Ownership | Naive Union | 0/4 | 0/0/4 | -/0.000/0.000 | 6/11 |
| Resource Ownership | ECAC | 0/4 | 0/0/4 | -/0.000/0.000 | 0/11 |

Type rows score the actual checks of that type. The paired column instead uses mutations targeting that type. Multi-target cases occur in multiple such denominators. [All metrics](metrics.csv) include raw confusion counts, paired contract transitions and separate system, cohort, target and check partitions for each method, view and profile. The [decisions](contract-decisions.csv) link baseline and mutant reasons to [support records](witnesses.json) by fingerprint.

## RQ2 · Attribution, complementarity and paired effects

Of the 18 full-view detections, 10 have confirmed new declarations within the matched descriptor scope. The remaining 8 have uncertain introduction. This is an observation-based endpoint. For example, TS-M10 has runtime evidence while the potential-interaction target remains UNKNOWN for ECAC. The [per-mutation table](per-mutation.csv) preserves these intent diagnostics, persistent violations and observed losses. AS-M07, ES-M06 and TS-M06 are all missed removals. Naive Union flags the first and last against the reference, but absence alone cannot establish removal.

| Cohort | Profile | Method | Paired | Unavailable | Definite | Contract P/R/F1 |
| --- | --- | --- | --- | --- | --- | --- |
| historical | original | Naive Union | 9/11 | 5 | 61/61 | 0.818/0.818/0.818 |
| historical | original | ECAC | 9/11 | 5 | 11/61 | 0.818/0.818/0.818 |
| historical | expanded-v1 | Naive Union | 13/16 | 0 | 86/86 | 0.867/0.812/0.839 |
| extension | expanded-v1 | Naive Union | 5/17 | 0 | 71/87 | 0.615/0.421/0.500 |
| historical | expanded-v1 | ECAC | 13/16 | 0 | 15/86 | 0.867/0.812/0.839 |
| extension | expanded-v1 | ECAC | 5/17 | 0 | 19/87 | 1.000/0.263/0.417 |

Original and expanded historical rows overlap. The original source-dependent views lack historical TeaStore inputs. On the 11 common full-view cases the original and expanded profiles recover 9 and 9 mutations respectively. See [every view including unavailable cells](ablations.csv). No extension is assigned an original acquisition.

Dropping source, deployment or runtime from the full view loses 0, 7, 8 detections respectively. There are 0 full hits missed by every single family. The [matched ID sets](complementarity.csv) show overlap and reversals. Source-level target resolution may itself use deployment bindings. These differences describe evidence projections, without isolating causal effects.

| Left | Right | Both | Left only | Right only | Neither | Effect [interval] | Flip p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Naive Union | ECAC | 18 | 0 | 0 | 15 | 0.0 [0.0, 0.0] | 1.0 |
| D | Full | 10 | 0 | 8 | 15 | 24.2 [18.2, 27.3] | 0.25 |
| D+R | Full | 18 | 0 | 0 | 15 | 0.0 [0.0, 0.0] | 1.0 |
| R | Full | 11 | 0 | 7 | 15 | 21.2 [18.2, 27.3] | 0.25 |
| S | Full | 1 | 0 | 17 | 15 | 51.5 [45.5, 54.5] | 0.25 |
| S+D | Full | 10 | 0 | 8 | 15 | 24.2 [18.2, 27.3] | 0.25 |
| S+R | Full | 11 | 0 | 7 | 15 | 21.2 [18.2, 27.3] | 0.25 |

Effects are right minus left in percentage points. The method contrast compares ECAC with Naive Union. Each view contrast compares full with the listed view under ECAC. The methods have the same paired hit sets in the expanded views. The two-sided system flip calculation enumerates 8 sign assignments under hypothetical independent, symmetric system effects. Dependence within systems precludes ordinary independent-pair McNemar inference here.

| Measure | Naive Union | ECAC | Difference in points [interval] |
| --- | --- | --- | --- |
| Decision Coverage | 90.8% | 19.7% | -71.1 [-78.7, -60.8] |
| Incorrect Satisfaction Rate | 28.6% | 2.9% | -25.7 [-33.3, -16.7] |
| Incorrect Violation Rate | 5.1% | 1.4% | -3.6 [-10.2, 0.0] |
| Contract Recall | 60.0% | 51.4% | -8.6 [-9.1, -8.3] |

The full-view detection rate has a descriptive system bootstrap interval of [45.5%, 63.6%]. Brackets give empirical 2.5th and 97.5th percentiles from ordered resamples of entire systems. With only three systems these ranges can be degenerate and cannot justify population or significance claims. [Paired data](paired-comparisons.csv) include exact discordant IDs, effect sizes, exclusions, leave-one-system-out sensitivity and original-profile contrasts. Related interventions across systems further weaken independence.

## RQ3 · Partial runtime evidence

| View | Method | Kept | Hits | False SAT | Unknown | Edit recall | Contract recall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R | Naive Union | 100% | 11 [11, 11] | 12 [12, 12] | 38.2% | 32.4% | 34.3% |
| R | ECAC | 100% | 11 [11, 11] | 0 [0, 0] | 92.5% | 32.4% | 31.4% |
| Full | Naive Union | 100% | 18 [18, 18] | 10 [10, 10] | 9.2% | 52.9% | 60.0% |
| Full | ECAC | 100% | 18 [18, 18] | 1 [1, 1] | 80.3% | 52.9% | 51.4% |
| R | Naive Union | 75% | 8 [7, 9] | 13 [12, 14] | 43.4% | 23.5% | 25.7% |
| R | ECAC | 75% | 8 [7, 9] | 0 [0, 0] | 94.2% | 23.5% | 22.9% |
| Full | Naive Union | 75% | 16 [15, 16] | 12 [12, 13] | 9.2% | 47.1% | 54.3% |
| Full | ECAC | 75% | 16 [15, 16] | 1 [1, 1] | 81.5% | 47.1% | 45.7% |
| R | Naive Union | 50% | 8 [4, 9] | 12 [11, 15] | 49.1% | 23.5% | 25.7% |
| R | ECAC | 50% | 8 [4, 9] | 0 [0, 0] | 94.2% | 23.5% | 22.9% |
| Full | Naive Union | 50% | 15 [13, 16] | 13 [12, 15] | 9.2% | 44.1% | 51.4% |
| Full | ECAC | 50% | 15 [13, 16] | 1 [1, 1] | 82.1% | 44.1% | 42.9% |
| R | Naive Union | 25% | 4 [2, 5] | 12 [7, 13] | 56.6% | 11.8% | 14.3% |
| R | ECAC | 25% | 4 [2, 5] | 0 [0, 0] | 97.1% | 11.8% | 11.4% |
| Full | Naive Union | 25% | 13 [11, 14] | 15 [14, 17] | 9.2% | 38.2% | 45.7% |
| Full | ECAC | 25% | 13 [11, 14] | 1 [1, 1] | 83.8% | 38.2% | 37.1% |

Rows show medians across 5 fixed trace rankings at reduced levels and one unmodified result at 100%. Brackets show observed seed ranges for counts. The denominator stays at 33 paired mutations per condition. False SAT counts use 35 positives. Unknown rates use 173 decisions. Structural and contract recall use 34 edits and 35 positive checks respectively. The [seed results](robustness.csv) retain lost and gained IDs. [All four runtime views](robustness-summary.csv) and [individual outcomes](robustness-pairs.csv) use [selection vectors](derived/trace-masks.jsonl) with [realized trace and span counts](derived/trace-retention.csv). Views without runtime evidence remain fixed. Trace deletion is an offline sensitivity analysis. It cannot simulate live sampling or workload changes.

### Independently recorded repetitions

| Mutation | Profile | Runtime | Full |
| --- | --- | --- | --- |
| AS-M08 | core | 0/3 | 3/3 |
| ES-M08 | shop | 0/3 | 0/3 |
| TS-M10 | tea | 2/2 | 2/2 |
| TS-M10 | tea-extra | 1/1 | 1/1 |

Each cell reports paired detections over executions for a single condition. Both methods agree here. The [run ledger](workload-runs.csv) includes the primary and each repeat, with the actual baseline digest. TeaStore's extra product request in the third run had its own baseline and retained the TS-M10 result. One changed workload for one mutation does not establish invariance. Repeats never enter the primary denominator.

## RQ4 · Efficiency and provenance

The [benchmark report](performance.md) gives measured wall time, peak resident memory, variability and evidence volume. All 6 isolated evaluations reproduce the corresponding full-view graph, support and verdict digest across both roles. Frozen acquisition durations include queue delays and are excluded from replay. Graph witnesses locate evidence without certifying completeness.

## Threats and reproduction

Legacy mutation design, reused baselines, partial instrumentation, bounded static extraction and synthetic labels limit interpretation. The original workloads do not exercise every target. Source roots, aliases and unresolved bindings constrain detection. There is no real-world longitudinal validation. See [assumptions and threats](../../../cases/study/evaluation-v1/method.md#threats-to-validity), the [manifest](manifest.json) and the [frozen input hashes](input-hashes.json).

From the repository root with the project environment installed, verify archived measurements by hash and independently replay all substantive tables. To remeasure, choose a fresh output directory.

```powershell
.\.venv\Scripts\python.exe tools/run_evaluation.py --verify
.\.venv\Scripts\python.exe tools/run_evaluation.py --output workspaces/evaluation-reproduction
```
