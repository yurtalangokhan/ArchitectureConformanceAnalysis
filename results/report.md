# Evidence-completeness-aware architecture conformance in microservice systems

## Abstract

A missing dependency in an architecture graph can indicate either a removed binding or a gap in observation. We studied how this ambiguity affects conformance checks on 33 controlled mutations in OpenTelemetry Astronomy Shop, .NET eShop and TeaStore. Each mutation had a designated baseline. With source, deployment and runtime evidence, the evaluated methods detected the same 18 mutations. Evidence-completeness-aware conformance (ECAC) reduced incorrect satisfaction from 10 to 1 among 35 expected violations relative to Naive Union, while decision coverage fell from 90.8% to 19.7%. A simpler rule that abstained without positive evidence reproduced every structural verdict from ECAC.

In a separate retrospective analysis, we enumerated bounded classes of deployment declarations. Completeness certificates resolved 43 previously unknown decisions across baseline and mutant checks. Seven decisions agreed with separately reviewed patch labels, including three required binding removals. The remaining 36 lack independent accuracy labels. These results support a limited claim about the value of proving absence within a specified declaration language. The broader structural comparison found no advantage over witness-based abstention.

## Study design

### Units of analysis and evidence

The [catalog](study/evaluation-v1/mutation-catalog.csv) contains 11 distinct mutations per system. The study combines an original cohort of 16 mutations with 17 additional interventions. The final TeaStore case, [TS-M11](study/acquisition-v2/report.md), was selected after the earlier 32 outcomes were available. Its deployment configuration adds a direct address for the authentication service.

The original [pooled analysis](real-experiments/master/pooled-results-discussion.md) matched 13 of 16 target sets. Pooling can credit an interaction that already existed at baseline. A [role-separated audit](study/baseline-v1/empirical-validity-report.md) also found 13 paired matches, of which six had a confirmed new declaration. The [historical contract comparison](study/contracts-v1/comparison.csv) scored 86 mutant checks in that cohort. These observations recur in the full study and contribute no additional mutations.

The [acquisition records](study/evaluation-v1/acquisition-attempts.csv) document 42 attempts in the extension, including 12 invalid attempts. The valid executions comprise seven baselines, 17 primary mutant runs and six repeats. We retained the failed attempts and scored one primary pair per intervention. The [evidence inventory](study/evaluation-v1/evidence-inventory.csv) maps 66 roles to 49 distinct trace contents, including 16 distinct baselines. Some mutants therefore share a baseline.

The [source comparison](study/ablation-v1/ablations.csv) distinguishes the original acquisition profile from the expanded profile. The original profile lacked TeaStore source inputs. On the 11 historical pairs with all inputs in both profiles, both profiles detected nine mutations. With expanded source coverage, the [full comparison](study/evaluation-v1/tables/profiles.csv) detected 13 of 16 historical mutations and five of 17 additional mutations. The extension has no original-profile measurements.

### Conformance and mutation detection

Each evaluator receives the same admissible evidence for a given role, view and contract. A deployment binding supports a **declared** dependency, source code a **potential** interaction and a trace an **observed** interaction. The **structural** interpretation accepts support from any of these families. A positive result in one family cannot establish what happened in another.

- **Naive Union** evaluates the reconstructed graph and can use a missing edge to decide a contract.
- **Witness-Only Union** retains definitive decisions supported by positive evidence and returns UNKNOWN for decisions based solely on assumed absence.
- **ECAC** also permits an absence decision when independently justified inventories cover the entire query. Conflicting evidence can require abstention. We evaluate ECAC with and without eligible certificates.

A [paired detection](study/evaluation-v1/per-mutation.csv) requires every expected edit and every target violation newly observed relative to the designated baseline. A reference match requires the target verdicts in the mutant alone. Attribution is narrower still. A new declaration requires comparable descriptors with matching boundaries. The [decision rules](../docs/research/evidence-completeness.md) distinguish these claims.

## Which evidence exposes architectural changes?

The [seven evidence views](study/evaluation-v1/tables/views.csv) use the same 33 mutations. S denotes source, D deployment and R runtime. The table reports ECAC. Paired detections agree with Naive Union across these views. Precision, recall and F1 use micro-aggregated counts.

| Evidence | Detected | Rate | Edit P/R/F1 | Contract P/R/F1 |
| --- | --- | --- | --- | --- |
| S | 1/33 | 3.0% | 0.500/0.029/0.056 | 1.000/0.029/0.056 |
| D | 10/33 | 30.3% | 0.833/0.294/0.435 | 1.000/0.286/0.444 |
| R | 11/33 | 33.3% | 0.647/0.324/0.431 | 0.846/0.314/0.458 |
| S+D | 10/33 | 30.3% | 0.833/0.294/0.435 | 1.000/0.286/0.444 |
| S+R | 11/33 | 33.3% | 0.786/0.324/0.458 | 0.846/0.314/0.458 |
| D+R | 18/33 | 54.5% | 0.857/0.529/0.655 | 0.900/0.514/0.655 |
| Full | 18/33 | 54.5% | 0.857/0.529/0.655 | 0.900/0.514/0.655 |

Removing deployment evidence from the full view lost seven detections. Removing runtime evidence lost eight. Deployment plus runtime recovered the full set of 18. Source analysis changed individual contract judgments even when the paired hit set was unchanged. Resolution of a source target may itself use a deployment binding. These [overlaps](study/evaluation-v1/complementarity.csv) describe the available records and cannot isolate causal effects.

[System results](study/evaluation-v1/tables/systems.csv) show seven detections in Astronomy Shop, five in eShop and six in TeaStore. Ten of the 18 hits had a confirmed new declaration. The other eight have uncertain attribution. Against the partial design reference, structural scoring counted 18 true positives, 854 false positives and 16 false negatives. Against the observed baseline, the corresponding counts were 18, three and 16. The difference shows how strongly existing discrepancies affect reference-based scoring.

[Contract categories](study/evaluation-v1/tables/types.csv) also differed. Both methods detected 15 of 18 mutations targeting forbidden relations and one of three targeting mediation. All exposure, resource ownership and required-relation targets were missed under the paired structural endpoint. Some mutations target more than one category. The category counts overlap.

## How much does abstention explain?

The [full structural comparison](study/completeness-v1/tables/primary.csv) covers 173 mutant checks. The contract model labels 35 as violations and 138 as satisfactions. False satisfaction (FS) and false violation (FV) use those respective denominators. Coverage is the fraction with a definitive verdict. Conditional accuracy uses only definitive verdicts. UNKNOWN on a positive reduces recall.

| Method | Detected | Contract P/R/F1 | Coverage | Conditional accuracy | FS | FV | Unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Naive Union | 18/33 | 0.750/0.600/0.667 | 90.8% | 89.2% | 10/35 | 7/138 | 16 |
| Witness-Only Union | 18/33 | 0.900/0.514/0.655 | 19.7% | 91.2% | 1/35 | 2/138 | 139 |
| ECAC | 18/33 | 0.900/0.514/0.655 | 19.7% | 91.2% | 1/35 | 2/138 | 139 |
| ECAC with certificates | 18/33 | 0.900/0.514/0.655 | 19.7% | 91.2% | 1/35 | 2/138 | 139 |

ECAC reduced incorrect satisfaction by 25.7 percentage points and coverage by 71.1 points relative to Naive Union. ECAC returned correct definitive answers on 17.9% of all checks, compared with 80.9% for Naive Union. All 34 definitive ECAC decisions had traceable support. For Naive Union, 34 of 157 did. Both methods incorrectly flagged the same pre-existing Astronomy Shop interaction in AS-M02 and AS-M03.

Witness-Only Union and certificate-free ECAC agreed on [1,211 baseline and 1,211 mutant verdicts](study/completeness-v1/method-agreement.csv) across seven views. These are repeated comparisons on the same cases. No declaration certificate covers the unrestricted structural query. The measured structural results therefore provide no evidence of an incremental benefit from completeness reasoning.

## When can completeness establish absence?

The retrospective [declaration analysis](study/completeness-v1/scope-eligibility.csv) asks a narrower question. For each eligible role we enumerated direct service address imports in Astronomy Shop, direct project references in eShop and explicit registry or service address slots in TeaStore. We compared each [descriptor inventory](study/completeness-v1/completeness-certificates.jsonl) with the reconstructed witnesses. Each certificate binds the revision, role, artifacts, relation and endpoint boundaries. The inventory adds no edges to the observed graph.

| System | Snapshots | Issued | Conflicts | Empty inventories |
| --- | --- | --- | --- | --- |
| astronomy-shop | 6 | 72 | 0 | 48 |
| eshop | 7 | 63 | 0 | 49 |
| teastore | 7 | 70 | 0 | 35 |

The [validation ledger](study/completeness-v1/certificate-validation.csv) records 205 certificates across 20 snapshots without an empirical inventory conflict. The [rejection ledger](study/completeness-v1/certificate-rejections.csv) separately records 19 historical bundle exclusions and 20 unsuitable exposure candidates. Those groups have different units from issued certificates. Four of 16 [synthetic controls](study/completeness-v1/certificate-controls.csv) triggered conflict abstention. Controls contribute no empirical detections.

Of 173 checks per role, 38 concerned declarations fully inside the verified boundaries. The [transition ledger](study/completeness-v1/verdict-transitions.csv) compares definitive counts before and after certification. The change in coverage is in percentage points.

| Role | Eligible | Before | After | Change (pp) | To satisfied | To violated | Unlabelled |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 38 | 16 | 38 | +57.9 | 22 | 0 | 18 |
| mutant | 38 | 17 | 38 | +55.3 | 18 | 3 | 18 |

Of the 43 transitions, 40 led to satisfaction and three to violation. The 22 baseline transitions represent just five distinct combinations of scope and contract. Mutant transitions span 15 mutation IDs. Seven transitions matched [author-reviewed patch labels](../cases/study/completeness-v1/declaration-review.yaml), with no newly incorrect labelled decision. The 36 unlabelled transitions receive no accuracy score. Naive Union also matched the reviewed labels. The certificate records which finite inventory justifies a negative conclusion.

### Three removed bindings

In [AS-M07, ES-M06 and TS-M06](study/completeness-v1/removal-analysis.csv), the required declaration changed from SATISFIED to VIOLATED under certification. Withholding mutant certificates left all three mutant decisions UNKNOWN for ECAC. The removed items were the frontend address for the ad service, the Aspire project reference to the webhooks API and the image service's registry binding, respectively.

ES-M06 illustrates why the distinction matters. The [patch](../mutations/patches/eshop/ES-M06.patch) removed the explicit project reference while the source client registration remained. The potential and structural checks stayed SATISFIED, and the observed interaction remained UNKNOWN. None of the three declaration diagnoses establishes runtime removal or increases the primary count of 18.

Other misses reflect extraction limits. In TS-M07 and TS-M08 the reconstructed relation was a call to `db`, while the target was a read from `database`. Both the endpoint identity and relation type differed. The [case analysis](study/completeness-v1/representative-cases.md) also documents unresolved source bindings and exposure predicates that the available extractors could not establish.

## How sensitive are decisions to partial traces?

We retained complete traces from frozen captures at four levels. Reduced levels use [five deterministic rankings](../cases/study/evaluation-v1/protocol.yaml) with identical masks for shared captures. The [full-view ECAC results](study/evaluation-v1/tables/retention.csv) show medians and observed ranges across rankings. Each condition still contains 33 mutations, 34 expected edits, 35 expected violations and 173 contract decisions.

| Traces kept | Detections | False satisfaction | Unknown | Edit recall | Contract recall |
| --- | --- | --- | --- | --- | --- |
| 100% | 18 [18, 18] | 1 [1, 1] | 80.3% | 52.9% | 51.4% |
| 75% | 16 [15, 16] | 1 [1, 1] | 81.5% | 47.1% | 45.7% |
| 50% | 15 [13, 16] | 1 [1, 1] | 82.1% | 44.1% | 42.9% |
| 25% | 13 [11, 14] | 1 [1, 1] | 83.8% | 38.2% | 37.1% |

At 25% retention, Naive Union also detected a median of 13 mutations. Its median number of incorrect satisfactions rose from 10 to 15. Offline trace deletion measures sensitivity to missing records. Live workload changes and collector sampling involve additional mechanisms.

In the [separately recorded runs](study/evaluation-v1/workload-runs.csv), both methods detected AS-M08 in all three full-view executions and ES-M08 in none of three. TS-M10 was detected in both standard executions and in the one execution with an additional product request. A single workload variation offers limited evidence about general robustness.

## What does an unresolved decision cost?

The [risk and coverage analysis](study/completeness-v1/risk-coverage.csv) evaluates each deterministic method at its observed operating point. For hypothetical costs of false satisfaction, false violation and an unknown decision, respectively, total loss is `C_FS × N_FS + C_FV × N_FV + C_U × N_U`. Lower values indicate lower modelled loss.

| Scenario | Costs (FS/FV/U) | Naive Union | Witness-Only Union | ECAC | ECAC with certificates |
| --- | --- | --- | --- | --- | --- |
| Equal cost | 1/1/1 | 33 | 142 | 142 | 142 |
| Governance-oriented | 10/3/1 | 137 | 155 | 155 | 155 |
| Security-oriented | 20/5/1 | 251 | 169 | 169 | 169 |
| Safety-oriented sensitivity | 50/10/1 | 586 | 209 | 209 | 209 |
| High manual review cost | 10/3/5 | 201 | 711 | 711 | 711 |

For the structural checks, ECAC has lower loss than Naive Union exactly when `9 × C_FS + 5 × C_FV > 123 × C_U`. It ties Witness-Only Union throughout the [sensitivity grid](study/completeness-v1/cost-sensitivity.csv). The assumed costs are illustrative. The study did not measure organizational review costs.

## Computational cost and reproducibility

The [offline benchmark](study/evaluation-v1/performance.md) used three fresh processes per method on the same host. Each trial processed 66 graphs, 924 nodes and 1,838 edges across both roles. All six trials reproduced their method's graph, support and decision fingerprints. Median replay time was 6.07 seconds for Naive Union and 5.36 seconds for ECAC, with median absolute deviations of 0.61 and 0.20 seconds. Decision evaluation alone took medians of 16.11 and 38.83 milliseconds, respectively. Median peak resident memory was 90.67 and 90.92 MiB. Reconstruction accounted for most of the elapsed time. These measurements exclude evidence acquisition.

## Interpretation and limitations

The [paired analysis](study/evaluation-v1/paired-comparisons.csv) found no discordant full-view detections between Naive Union and ECAC. The descriptive interval for detection was 45.5% to 63.6% under resampling of entire systems. With three systems, reused baselines and related mutation categories, this interval cannot support a population estimate. Repeated runs, views, trace masks and verdicts are dependent. We draw no significance or causal conclusions.

The historical designs, partial instrumentation, limited source resolution and synthetic mutations constrain generality. The study has no longitudinal evidence from production systems. The declaration scopes were chosen retrospectively. The patch checks share design assumptions with the interventions, and [independent expert review](study/completeness-v1/ground-truth-review-status.md) is pending.

The additional evidence for completeness reasoning concerns explicit bindings whose entire declaration space could be checked. The same conclusion does not extend to unrestricted architectural absence. An independent assessment of the unresolved labels and a test on previously unseen descriptors would help establish how far the result transfers.

## Data availability

The [data index](README.md) links the original results, mutation-level outcomes, evidence, exclusions and tables. The [reproduction guide](../docs/reproduction.md) describes offline verification against the [structural](study/evaluation-v1/manifest.json) and [declaration](study/completeness-v1/manifest.json) manifests. The [system indexes](README.md#browse-by-system) link each mutation to its patch and paired observations.
