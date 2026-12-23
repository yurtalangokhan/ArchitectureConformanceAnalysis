# Empirical results for manuscript revision

The [reviewed supplement](../results/study/supplementary-reviewed-v1/README.md) consolidates
the closed experimental campaign. The original paired evaluation remains primary.
Tables use counts before rounding. The traceability matrix in Section 9 identifies the
source columns and filters. A dash denotes an unavailable estimate.

## 1. Study overview

| System | Historical pairs | Extension pairs | Distinct contract IDs | Mutant checks | Positive targets |
|---|---:|---:|---:|---:|---:|
| OpenTelemetry Astronomy Shop | 6 | 5 | 11 | 61 | 11 |
| .NET eShop | 5 | 6 | 11 | 61 | 12 |
| TeaStore | 5 | 6 | 11 | 51 | 12 |
| Total | 16 | 17 | 33 | 173 | 35 |

Each of the 33 mutations has a designated baseline and mutant. The 33 contract identifiers
span six types. Each pair uses its own applicable contract document. ES-M08 and TS-M08 each
target two contracts. The structural evaluation scores 35 expected violations and assumes
satisfaction for the other 138 mutant checks. Baseline verdicts describe the initial state.
They carry no structural correctness score.

The expanded source profile captures potential interactions. Deployment descriptors capture
declarations. Runtime traces capture observed interactions under the recorded workload.
Seven views combine these channels. Repeated views, roles and shared traces do not increase
the mutation sample. A paired hit requires every expected edit and every targeted violation
newly observed relative to that pair's baseline. Even a paired hit can reflect a change in
visibility. A reference discrepancy alone cannot establish an introduction.

## 2. Primary empirical results

### Full structural view

Each method detected **18/33 mutations (54.5%)**. Contract precision divides true violations
by all predicted violations. Recall divides true violations by all positive targets, including
abstentions in the denominator. F1 is their harmonic mean. FS counts incorrect SATISFIED
verdicts on positive targets. FV counts incorrect VIOLATED verdicts on assumed negatives.
Coverage counts definitive decisions. Conditional accuracy uses definitive decisions only.

| Method | SATISFIED | VIOLATED | UNKNOWN | Coverage | TP | FS | FV | Precision / recall / F1 | Conditional accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| Naive Union | 129 | 28 | 16 | 157/173 (90.8%) | 21 | 10/35 | 7/138 | 0.750 / 0.600 / 0.667 | 140/157 |
| Witness-Only Union | 14 | 20 | 139 | 34/173 (19.7%) | 18 | 1/35 | 2/138 | 0.900 / 0.514 / 0.655 | 31/34 |
| ECAC | 14 | 20 | 139 | 34/173 (19.7%) | 18 | 1/35 | 2/138 | 0.900 / 0.514 / 0.655 | 31/34 |
| ECAC with certificates | 14 | 20 | 139 | 34/173 (19.7%) | 18 | 1/35 | 2/138 | 0.900 / 0.514 / 0.655 | 31/34 |

ECAC abstained on 109 correct and 14 incorrect Naive Union decisions. The remaining
16 abstentions were common to both. The lower error counts accompany lower coverage
and recall. Correct decisions over all checks fell from 140/173 to 31/173. The incorrect
satisfaction on ES-M06 retained source support after an AppHost reference was removed.
Both ECAC incorrect violations concern AS-C001, already observed at the baselines of
AS-M02 and AS-M03. Restricted declaration certificates cannot settle unrestricted structural
absence. Witness-Only Union and ECAC matched on 2,422/2,422 structural role checks across views.

| System | Method | Paired hits | SAT / VIOL / UNKNOWN | Definitive | TP / targets | FS / FV counts | Precision / recall / F1 |
|---|---|---:|---|---:|---:|---:|---|
| Astronomy Shop | Naive Union | 7/11 | 51 / 10 / 0 | 61/61 | 8/11 | 3 / 2 | 0.800 / 0.727 / 0.762 |
| Astronomy Shop | ECAC | 7/11 | 4 / 9 / 48 | 13/61 | 7/11 | 0 / 2 | 0.778 / 0.636 / 0.700 |
| eShop | Naive Union | 5/11 | 44 / 11 / 6 | 55/61 | 6/12 | 5 / 5 | 0.545 / 0.500 / 0.522 |
| eShop | ECAC | 5/11 | 6 / 5 / 50 | 11/61 | 5/12 | 1 / 0 | 1.000 / 0.417 / 0.588 |
| TeaStore | Naive Union | 6/11 | 34 / 7 / 10 | 41/51 | 7/12 | 2 / 0 | 1.000 / 0.583 / 0.737 |
| TeaStore | ECAC | 6/11 | 4 / 6 / 41 | 10/51 | 6/12 | 0 / 0 | 1.000 / 0.500 / 0.667 |

Witness-Only Union and ECAC with certificates match the ECAC rows for each system.
The Reflexion Model-inspired comparator covers only 108/173 compatible checks and 21/33
mutations with all targets eligible. It matched Naive Union on 108/108 verdicts.
All three compared methods detected 15/21 eligible mutations.

### Reconstruction modes and evidence ablation

S denotes source, D deployment and R runtime. Paired hits and structural edit counts are
identical for Naive Union and ECAC in each view. Each row covers 33 pairs and 173 mutant
checks. Structural edits and contract violations use different denominators.

| View | Hits | Edit TP / FP / FN | Edit P / R / F1 | Naive definitive | ECAC definitive | ECAC contract P / R / F1 |
|---|---:|---|---|---:|---:|---|
| S | 1 | 1 / 1 / 33 | 0.500 / 0.029 / 0.056 | 81 | 11 | 1.000 / 0.029 / 0.056 |
| D | 10 | 10 / 2 / 24 | 0.833 / 0.294 / 0.435 | 157 | 23 | 1.000 / 0.286 / 0.444 |
| R | 11 | 11 / 6 / 23 | 0.647 / 0.324 / 0.431 | 107 | 13 | 0.846 / 0.314 / 0.458 |
| S+D | 10 | 10 / 2 / 24 | 0.833 / 0.294 / 0.435 | 157 | 24 | 1.000 / 0.286 / 0.444 |
| S+R | 11 | 11 / 3 / 23 | 0.786 / 0.324 / 0.458 | 127 | 23 | 0.846 / 0.314 / 0.458 |
| D+R | 18 | 18 / 3 / 16 | 0.857 / 0.529 / 0.655 | 157 | 33 | 0.900 / 0.514 / 0.655 |
| S+D+R | 18 | 18 / 3 / 16 | 0.857 / 0.529 / 0.655 | 157 | 34 | 0.900 / 0.514 / 0.655 |

Adding runtime to deployment yielded eight additional hits out of 33 pairs (+24.2 percentage
points). The archived whole-system bootstrap range was +18.2 to +27.3 points. Adding source
to that combination yielded no additional paired hit. The full view retained three
unexpected structural changes and missed 16 of 34 expected edits. Of 18 paired hits,
10 have descriptor confirmation. Attribution remains uncertain for eight.

## 3. Evidence completeness analysis

The inventory covers 66 role records with 49 distinct trace contents. The expanded views
were available for 33/33 pairs. Workload verification was recorded for 54/66 roles and
unavailable for 12. AS-M02 has one unresolved mutant source endpoint. The extension ledger
retains 12 invalid attempts among 42. Neither retries nor shared observations add pairs.
The 15 full-view misses comprise four source extraction limitations, three unconfirmed
activations, three unsupported absence inferences, three exposure mapping limitations and
two relation-type mismatches. These retrospective categories can have multiple underlying causes.

| Bounded declaration unit | Before certification | After certification | Newly SATISFIED | Newly VIOLATED |
|---|---:|---:|---:|---:|
| Baseline assessments | 16/38 | 38/38 | 22 | 0 |
| Mutant assessments | 17/38 | 38/38 | 18 | 3 |
| All assessments | 33/76 | 76/76 | 40 | 3 |
| Distinct queries across roles | 17/39 | 39/39 | 19 | 3 |

The audit counted 205 issued slices from 20 matched snapshots, including 132 empty slices
and zero inventory conflicts. It rejected 19 descriptor bundles and 20 exposure candidates
under separate eligibility rules. The 16 synthetic controls carry no empirical weight.
Of the 43 changed assessments, seven had prior author patch labels. The other 36 mapped
to 18 distinct review queries. Three queries overlap the two sources because descriptor
content is reused. The sources remain separate. Certificate support is specific to the
pinned syntax and configuration. An unobserved runtime edge cannot establish removal.

## 4. Mutation-design expert validation

Reviewer A, a software architect, and reviewer B, a senior software engineer, independently
assessed 33 designs each before discussion. A recorded 23 acceptances and 10 revisions.
B recorded 26 acceptances and seven revisions. Neither used rejection. The initial matrix
contains 23 joint acceptances, seven joint revision requests and three A-revise/B-accept
splits (AS-M02, ES-M04 and TS-M02). Agreement was 30/33 (90.91%). Expected agreement
was 668/1,089. Unweighted Cohen’s κ was 322/421 (0.7648).

Consensus adjudication covered all ten cases outside joint acceptance. All ten received
`revise`, with zero acceptances or rejections at the meeting. Human assessment is complete.
The [technical revisions](expert-review-limitations.md) remain outstanding. No subsequent
acceptance rate is available. The meeting supplies one consensus record per case, so
inter-rater agreement pertains only to the initial submissions.

## 5. Declaration validation

The same reviewers independently assessed the blind declaration packet before reconciliation.
They had prior exposure to the study through the design review. Their 36 individual ratings
formed 18 pairs. The 36 underlying experimental assessments are a separate mapping from those
queries to mutation, role and contract. The combined submission covered all 18 queries and
was consistent with the bounded decisions on 18/18 queries and 36/36 mapped rows.

| A rows, B columns | SATISFIED | VIOLATED | UNRESOLVED | Total |
|---|---:|---:|---:|---:|
| SATISFIED | 18 | 0 | 0 | 18 |
| VIOLATED | 0 | 0 | 0 | 0 |
| UNRESOLVED | 0 | 0 | 0 | 0 |
| Total | 18 | 0 | 0 | 18 |

Raw agreement was 18/18 (100%). There were no splits or unresolved ratings. Both observed
and expected agreement were 1.0. Cohen’s κ is **undefined** because its denominator is zero.
The small single-category sample provides no estimate of discrimination between satisfaction
and violation. Shared assumptions and prior exposure limit the independence of this evidence.
Agreement alone cannot establish correctness.

## 6. Sensitivity and robustness

### Structural reference assumptions

All scores below use the frozen full-view mutant verdicts. A is the primary reference.
B removes 138 assumed negatives. C removes the persistent AS-C001 baseline discrepancies
in AS-M02 and AS-M03 for every method. D has no independently labelled structural checks
(0/173), so no performance measure is available. Witness-Only Union matches ECAC in A–E.
Differences are alternative minus A, calculated before rounding.

| Scenario | Method | Definitive / included | TP / positives | FS | FV / negatives | P / R / F1 | Δ F1 |
|---|---|---:|---:|---:|---:|---|---:|
| A original | Naive Union | 157/173 | 21/35 | 10 | 7/138 | 0.750 / 0.600 / 0.667 | 0 |
| A original | ECAC | 34/173 | 18/35 | 1 | 2/138 | 0.900 / 0.514 / 0.655 | 0 |
| B targets | Naive Union | 31/35 | 21/35 | 10 | — | — / 0.600 / — | — |
| B targets | ECAC | 19/35 | 18/35 | 1 | — | — / 0.514 / — | — |
| C baseline exclusion | Naive Union | 155/171 | 21/35 | 10 | 5/136 | 0.808 / 0.600 / 0.689 | +0.022 |
| C baseline exclusion | ECAC | 32/171 | 18/35 | 1 | 0/136 | 1.000 / 0.514 / 0.679 | +0.025 |
| E hypothetical | Naive Union | 155/171 | 15/28 | 9 | 12/143 | 0.556 / 0.536 / 0.545 | −0.121 |
| E hypothetical | ECAC | 33/171 | 12/28 | 1 | 7/143 | 0.632 / 0.429 / 0.511 | −0.144 |

E substitutes SATISFIED for five targeted violations only as a hypothetical structural
assumption. AS-M08, AS-M11, ES-M11 and TS-M11 proposed declared intent. ES-M02 proposed
structural intent but changed an AppHost binding. None establishes runtime conformance.
The substituted outcomes do not supersede original structural labels or separate declaration
checks. All five verdicts were VIOLATED, so the assumed changes add five false violations.
AS-M02/AS-C002 and AS-M04/AS-C004 lack definitive alternative labels. E excludes only
these two checks from all score components. ES-M04, TS-M02 and TS-M04 retain their targets.
No prediction or paired hit was recomputed under an alternative oracle.

### Post-hoc restriction to initial joint acceptance

The initial votes select 23 designs. Removing all 49 checks associated with the other ten
leaves 124 checks, including 25 positives. All four full-view methods detected 11/23
(47.8%) compared with 18/33 (54.5%) in the full corpus. The systems contribute different
design mixes. Selection on review outcomes can introduce bias.

| System | Method | Hits | Definitive | SAT / VIOL / UNKNOWN | TP / targets | FS / FV counts | P / R / F1 |
|---|---|---:|---:|---|---:|---:|---|
| All | Naive Union | 11/23 | 109/124 | 90 / 19 / 15 | 14/25 | 7 / 5 | 0.737 / 0.560 / 0.636 |
| All | ECAC | 11/23 | 23/124 | 11 / 12 / 101 | 11/25 | 1 / 1 | 0.917 / 0.440 / 0.595 |
| Astronomy Shop | Naive Union | 4/7 | 39/39 | 33 / 6 / 0 | 5/7 | 2 / 1 | 0.833 / 0.714 / 0.769 |
| Astronomy Shop | ECAC | 4/7 | 7/39 | 2 / 5 / 32 | 4/7 | 0 / 1 | 0.800 / 0.571 / 0.667 |
| eShop | Naive Union | 3/8 | 40/45 | 32 / 8 / 5 | 4/9 | 4 / 4 | 0.500 / 0.444 / 0.471 |
| eShop | ECAC | 3/8 | 8/45 | 5 / 3 / 37 | 3/9 | 1 / 0 | 1.000 / 0.333 / 0.500 |
| TeaStore | Naive Union | 4/8 | 30/40 | 25 / 5 / 10 | 5/9 | 1 / 0 | 1.000 / 0.556 / 0.714 |
| TeaStore | ECAC | 4/8 | 8/40 | 4 / 4 / 32 | 4/9 | 0 / 0 | 1.000 / 0.444 / 0.615 |

Witness-Only Union and ECAC with certificates match the restricted ECAC scores.
Relative to A, contract F1 changes by −0.030 for Naive Union and −0.060 for ECAC.
The restriction changes the sample as well as the denominator.

## 7. Threats to validity

- Controlled edits in three systems limit generalization. Untargeted structural labels
  depend on an assumed reference, and design reviewers saw proposed expectations.
- Source roots, extractor coverage, identifier resolution, descriptor profiles and trace
  retention constrain observation. Workload success cannot verify each conditional branch.
- Shared baselines, repeated contracts and related views induce dependence. Whole-system
  resampling with three systems supports descriptive comparisons only.
- The same experts contributed both reviews. Their prior exposure, uniform declaration
  decisions and the ten deferred design changes constrain validity claims.

## 8. Future work

Correlate triggering events with downstream runtime evidence. Specify separate obligations
for declared dependencies, potential calls and observed interactions. Reassess revised
designs with stronger activation checks. Extend independent validation to unfamiliar
reviewers and both decision categories. Evaluate additional systems and naturally occurring
drift cases in future studies. None of these changes forms part of this release.

## 9. Traceability matrix

Rows above give the numerators, denominators and system strata. The references below
identify the corresponding artifact paths and fields. Use `expanded-v1`, the indicated
view and the mutant role for structural scores. Select `all` for pooled estimates.

| Metric and observed value | Unit and scope | Source artifact | Fields or computation |
|---|---|---|---|
| 16 historical + 17 extension = 33 pairs, 11 per system | Unique mutation | [Catalog](../results/study/evaluation-v1/mutation-catalog.csv) | `mutation, system, status, contracts, violations` |
| 33 contract IDs, six types, 173 checks, 35 targets | Full structural mutant | [Decisions](../results/study/completeness-v1/intent-aware-decisions.csv), [catalog](../results/study/evaluation-v1/mutation-catalog.csv) | Distinct `contract, type` for ECAC, count rows and split `violations` by pipe |
| 18/33 hits, 157/173 and 34/173 definitive, all system rows in §2 | Full view per method | [Primary](../results/study/supplementary-reviewed-v1/sensitivity/primary.csv) | `system, method, detected, mutations, satisfied, violated, unknown, definitive, total` |
| FS 10/35 and 1/35, FV 7/138 and 2/138, accuracy 140/157 and 31/34 | Mutant micro counts | [Primary](../results/study/supplementary-reviewed-v1/sensitivity/primary.csv) | `incorrect_satisfactions, expected_violations, false_positive, expected_satisfactions, true_positive, true_negative, conditional_accuracy, contract_precision, contract_recall, contract_f1` |
| 109 correct and 14 incorrect decisions became unknown, 16 remained unknown, 2,422 role matches | Full transitions and seven views | [Summary](../results/study/supplementary-reviewed-v1/summary.json) | `transitions.primary_transition` and `transitions.structural_agreement` by role |
| 108/108 comparator matches, 15/21 hits | Eligible triples and mutations | [Summary](../results/study/supplementary-reviewed-v1/summary.json) | `reflexion.matching_naive, eligible_mutant_assessments, paired_hits, eligible_mutations` |
| 1, 10, 11, 10, 11, 18, 18 hits per 33, full edit counts 18/3/16 | Seven views in §2 | [Metrics](../results/study/evaluation-v1/metrics.csv) | `view, method, available, detected, definitive, structural_tp, structural_fp, structural_fn` and structural and contract precision, recall, F1 |
| Gain 8/33, +24.2 points, range +18.2 to +27.3 | Deployment to deployment plus runtime | [Statistics](../results/study/supplementary-v1/sensitivity/statistical-sensitivity.csv) | `right_only, matched, difference_pp, difference_lo, difference_hi`, bounds × 100 |
| 49 distinct captures, workload verified 54/66, 12 absent flags, one unresolved endpoint | Both roles | [Inventory](../results/study/evaluation-v1/evidence-inventory.csv) | `runtime_sha256, role, workload_verified, unresolved` |
| 12/42 invalid attempts, 10/18 confirmed hits, 15/33 misses | Extension attempts and full paired hits | [Attempts](../results/study/evaluation-v1/acquisition-attempts.csv), [summary](../results/study/supplementary-reviewed-v1/summary.json) | `valid`, `mutations.confirmed, hits, uncertain, misses, failures` |
| 205 issued, 132 empty, 0 conflicts, 20 snapshots, 19 and 20 rejections, 16 controls | Separate certificate units | [Audit](../results/study/supplementary-v1/certificates/certificate-audit-summary.json) | `issued, empty, conflicts, matched_snapshots, rejections_by_unit, synthetic_controls` |
| 33 to 76 of 76 and 17 to 39 of 39, 7 + 36 transitions, three overlapping queries | Bounded assessments and distinct queries | [Summary](../results/study/supplementary-reviewed-v1/summary.json) | `declarations.roles, assessments, contexts, transitions, sources, overlapping_contexts` |
| A 23/10, B 26/7 accept/revise, 30/33 matches, κ 0.7648 | Initial design pairs | [A](../results/study/expert-validation-v1/reviewer-a.csv), [B](../results/study/expert-validation-v1/reviewer-b.csv), [agreement](../results/study/expert-validation-v1/reviewer-agreement.json) | Join `mutation`, count `reviewer_decision`, compare `matches, matched, kappa` |
| 10/10 revise, 5 substitutions, 2 exclusions, 3 unchanged | Consensus, one record per case | [Consensus](../results/study/supplementary-reviewed-v1/validation/consensus.csv) | `mutation, contract, proposed_intent, final_decision, target_expectation` |
| 18/18 matches, 36 ratings, κ undefined, 36/36 mapped rows | Declaration pairs and experimental rows | [Agreement](../results/study/supplementary-reviewed-v1/validation/agreement.json), [summary](../results/study/supplementary-reviewed-v1/summary.json) | `reviewer_a, reviewer_b, confusion_matrix, raw_agreement, expected_agreement, kappa`, `declarations.sources.INDEPENDENT_HUMAN_REVIEW` |
| A–E totals 173, 35, 171, 0, 171 and §6 scores | Fixed predictions, alternative labels | [Scenarios](../results/study/supplementary-reviewed-v1/sensitivity/reference-label-sensitivity.csv), [changes](../results/study/supplementary-reviewed-v1/sensitivity/differences.csv) | `scenario, method, excluded_ids, total`, score fields as in §2 and `delta_contract_f1` |
| 11/23 hits, 109/124 and 23/124 definitive, 25 targets | Initial joint acceptances, per system and pooled | [Restricted scores](../results/study/supplementary-reviewed-v1/sensitivity/accepted-designs.csv) | Same columns as primary, both initial decisions equal `accept` |
