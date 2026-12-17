# Scoped completeness beyond witness-based abstention

Scoped completeness v1 · [Protocol](../../../cases/study/completeness-v1/protocol.yaml) · [Reproduction manifest](manifest.json) · [Publication assessment](publication-readiness.md) · [LaTeX tables](tables.tex)

## 1. Executive summary

The expanded structural corpus contains 33 paired mutations. Full-view detection remains 18/33. Witness-Only Union and certificate-free ECAC disagreed on 0 of 2422 role-specific structural checks across seven views. Scoped certificates resolved 43 previously unknown **declaration** decisions. Of these, 7 agreed with a separately anchored descriptor change, 0 newly contradicted a label and 36 lacked an independent label. Reused baselines and repeated policies contribute multiple decisions. These are not additional experiments.

## 2. Research motivation

Can scoped completeness reasoning provide definitive and correct architectural decisions beyond witness-based abstention? A positive witness can establish a forbidden relation or satisfy a requirement. Its absence in a finite scan usually leaves the question open. The distinction matters when a contract asks about an exhaustively enumerable declaration.

## 3. Retrospective design

The paired evaluation outcomes and proposed equivalence were known before this analysis. We replayed the [expanded suite](../../../cases/study/evaluation-v1/master-suite.yaml), checked the original role-specific decisions, support and full reconstruction fingerprints, and retained the original structural edit scores. Detection still requires every expected edit and every targeted violation newly observed. No trace deletion, workload, source scan or subject execution was performed.

Four populations are kept separate. The primary structural endpoint uses one pair per mutation. The declaration analysis includes only obligations completely expressible within one named projection. A subset has post-hoc patch-based labels, including a focused removal analysis. Synthetic two-node controls exercise semantics separately. Baseline checks are descriptive outside the separately reviewed declaration subset. Same-system changes, repeated evidence, variants and role reuse preclude independent-trial inference.

## 4. Witness-Only Union

The comparator keeps legacy definitive decisions with positive support under the selected policy and abstains on assumed absence. Existing UNKNOWN decisions stay unknown. It neither inspects expected labels nor requests proofs. The two ECAC variants share the same policies. No narrow certificate is admissible for the unrestricted structural endpoint.

| Method | Hits | P/R/F1 | Coverage | Cond. acc. | FS | FV | Unknown | Located | Absence | Loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Naive Union | 18/33 | 0.750/0.600/0.667 | 90.8% | 89.2% | 10/35 | 7/138 | 16 | 34/157 | 0 | 33 |
| Witness-Only Union | 18/33 | 0.900/0.514/0.655 | 19.7% | 91.2% | 1/35 | 2/138 | 139 | 34/34 | 0 | 142 |
| ECAC | 18/33 | 0.900/0.514/0.655 | 19.7% | 91.2% | 1/35 | 2/138 | 139 | 34/34 | 0 | 142 |
| ECAC with certificates | 18/33 | 0.900/0.514/0.655 | 19.7% | 91.2% | 1/35 | 2/138 | 139 | 34/34 | 0 | 142 |

The table uses the full view and 173 mutant checks. P/R/F1 refer to contract violations. FS divides incorrect satisfactions by positives and FV divides incorrect violations by negatives. Located support divides traceable definitive decisions by all definitive decisions. Loss uses the hypothetical equal-cost scenario. Undefined ratios are blank in CSV. See the [view, system and contract comparison](witness-only-comparison.csv).

| View | Baseline | Mutant |
| --- | --- | --- |
| Deployment | 173/173 | 173/173 |
| Deployment+Runtime | 173/173 | 173/173 |
| Runtime | 173/173 | 173/173 |
| Source | 173/173 | 173/173 |
| Source+Deployment | 173/173 | 173/173 |
| Source+Deployment+Runtime | 173/173 | 173/173 |
| Source+Runtime | 173/173 | 173/173 |

Each entry counts equal verdicts over comparisons with certificate-free ECAC. Across views there are 1211 baseline and 1211 mutant checks. [All pairwise agreements](method-agreement.csv) include strata. [Disagreements](method-disagreements.csv) retain method names, reasons and IDs. Agreement concerns verdicts and does not imply identical diagnostic explanations or universal equivalence.

## 5. Certificate eligibility and rejections

| System | Snapshots | Issued | Conflicts | Empty inventories |
| --- | --- | --- | --- | --- |
| astronomy-shop | 6 | 72 | 0 | 48 |
| eshop | 7 | 63 | 0 | 49 |
| teastore | 7 | 70 | 0 | 35 |

We checked 20 phase-specific role snapshots with matching acquisition records, yielding 205 independently enumerated outgoing slices. There were 0 inventory conflicts. The [rejection register](certificate-rejections.csv) records 19 historical bundle exclusions and 20 rejected exposure candidates. Bundles, selectors and slices are different units. Their counts do not form a single success rate. Ineligible inputs retain their unrestricted analysis.

The [descriptor archive](../../../evidence/study/completeness-v1/README.md) records how the files were recovered. Each scope binds a verified revision, role, descriptor, companion inputs and snapshot. One inventory covers a single source and relation within the named language. The evaluator receives only the existing observed support admissible for that language, with separate graph metadata and policy IDs. It never receives edges from the inventory. It compares observations with the [certificates](completeness-certificates.jsonl) through the existing CompleteSlice logic. The [validation table](certificate-validation.csv) exposes unexpected and missing edges.

- Astronomy Shop uses direct service address imports under pinned default host and port bindings. The overlay is inspected for competing slots. Other environment keys, startup dependencies, proxy configuration and live environment overrides lie outside the question.
- eShop uses explicit WithReference calls naming another project inside unconditional AddProject initializer chains. Each simple reference must resolve to a unique declared resource. Infrastructure resources, environment callbacks, extension bodies and conditional helper behavior are outside this direct syntax.
- TeaStore uses explicit registry host entries and named service address slots. An inherited application default, a database host and a published port have different meanings.

The finite profile defines the service names. Only direct entries of the specified forms belong to these inventories. Complete traversal alone cannot establish closure. Missing files, unresolved selected variables, unsupported direct chains, duplicate keys or ambiguous resolution prevent certification. A proof for one selector cannot establish absence in a general deployment policy, the source, runtime or unrestricted union.

## 6. Completeness-aware transitions

| Role | Eligible | Before | After | Change (pp) | To SAT | To VIOL | Unlabelled |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 38 | 16 | 38 | +57.9 | 22 | 0 | 18 |
| mutant | 38 | 17 | 38 | +55.3 | 18 | 3 | 18 |

The changed baseline rows reduce to 5 distinct scope and contract combinations. Changed mutant rows span 15 mutation IDs. These are repeated policy checks. Baseline reuse cannot multiply the independent evidence for completeness.

[Eligibility](scope-eligibility.csv) covers all full-view checks by role. [Transitions](verdict-transitions.csv) show every eligible comparison and unchanged structural verdict. [Impact](completeness-impact.csv) includes the outage scenario, in which mutant proofs are unavailable while baseline proofs remain. 4 of 16 [synthetic controls](certificate-controls.csv) produced a conflict abstention. These controls have no empirical weight.

The [descriptor checks](../../../cases/study/completeness-v1/declaration-review.yaml) were prepared separately from certificate generation using explicit signed patch lines, the pinned preimages and the contract definitions. They describe direct changes in the declared language. They are author assessments, with no external adjudication. Only these reviewed targets are scored for declaration correctness. A verified inventory match alone supplies no independent accuracy label.

| Role | Method | Decided | Correct | False SAT | False VIOL | Unknown |
| --- | --- | --- | --- | --- | --- | --- |
| baseline | Naive Union | 7/7 | 7 | 0 | 0 | 0 |
| baseline | Witness-Only Union | 3/7 | 3 | 0 | 0 | 4 |
| baseline | ECAC | 3/7 | 3 | 0 | 0 | 4 |
| baseline | ECAC with certificates | 7/7 | 7 | 0 | 0 | 0 |
| baseline | ECAC with mutant outage | 7/7 | 7 | 0 | 0 | 0 |
| mutant | Naive Union | 7/7 | 7 | 0 | 0 | 0 |
| mutant | Witness-Only Union | 4/7 | 4 | 0 | 0 | 3 |
| mutant | ECAC | 4/7 | 4 | 0 | 0 | 3 |
| mutant | ECAC with certificates | 7/7 | 7 | 0 | 0 | 0 |
| mutant | ECAC with mutant outage | 4/7 | 4 | 0 | 0 | 3 |

## 7. Intent-aware removals

The [post-hoc analysis](removal-analysis.md) reports direct bindings, wider declarations, source potential, observed calls and structural results separately. The three removal patches support 3/3 certified mutant violations on the bounded required declarations. The strict paired structural endpoint gives no removal credit for missing observations. These diagnoses cannot be added to the primary detections.

## 8. Decision utility and risk

| Scenario | Costs (FS/FV/U) | Naive Union | Witness-Only Union | ECAC | ECAC with certificates |
| --- | --- | --- | --- | --- | --- |
| Equal cost | 1/1/1 | 33 | 142 | 142 | 142 |
| Governance-oriented | 10/3/1 | 137 | 155 | 155 | 155 |
| Security-oriented | 20/5/1 | 251 | 169 | 169 | 169 |
| Safety-oriented sensitivity | 50/10/1 | 586 | 209 | 209 | 209 |
| High manual review cost | 10/3/5 | 201 | 711 | 711 | 711 |

![Discrete coverage and selective risk](risk-coverage.svg)

![Loss under five hypothetical cost assignments](decision-utility.svg)

Selective risk is the error share among definitive decisions. Conditional accuracy is its complement. Effectiveness divides correct definitive decisions by all labelled checks. Naive Union and certificate-free ECAC have effectiveness 80.9% and 17.9% respectively. A lower selective risk can coexist with fewer correct answers per submitted check. [Break-even analysis](break-even-analysis.md) gives exact cost inequalities and the finite sensitivity range. The [risk data](risk-coverage.csv) include the reviewed roles separately. No threshold sweep or continuous confidence curve is implied.

## 9. Evidence gaps and provenance

| Role | Intent | SAT | VIOL | UNKNOWN | Located / definitive |
| --- | --- | --- | --- | --- | --- |
| baseline | STRUCTURAL | 16 | 2 | 155 | 18/18 |
| baseline | DECLARED | 16 | 0 | 157 | 16/16 |
| baseline | POTENTIAL | 11 | 0 | 162 | 11/11 |
| baseline | OBSERVED | 0 | 2 | 171 | 2/2 |
| mutant | STRUCTURAL | 14 | 20 | 139 | 34/34 |
| mutant | DECLARED | 13 | 10 | 150 | 23/23 |
| mutant | POTENTIAL | 10 | 1 | 162 | 11/11 |
| mutant | OBSERVED | 0 | 13 | 160 | 13/13 |

Full-view ECAC decisions by intent. Only the structural mutant task has complete reference labels. The [intent distributions](intent-analysis.csv), [evidence gaps](evidence-gap-analysis.csv) and [provenance](provenance-analysis.csv) expose abstentions, missing endpoints and traceability. [Decision rows](intent-aware-decisions.csv) link positive and proof fingerprints to [support](support.json). [Representative cases](representative-cases.md) explain where source resolution, policy interpretation and deployment extraction differ.

## 10. Expert review readiness

[Independent review is pending](ground-truth-review-status.md). A blinded template and separate reviewer instructions are ready. No reviewer identity, agreement or kappa is claimed.

## 11. Threats to validity

Selector choices were retrospective. Small syntactic languages favor direct, artificial interventions. The reference documents are partial, the historical workload and instrumentation are uneven and aliases can misclassify endpoints. Unsupported behavior may occur through other declarations or execution paths. Authored patches and authored checks share assumptions. Reused baselines make some transitions repeated observations of the same declaration. Three benchmark systems provide no population, causal or longitudinal validation.

## 12. Scientific novelty assessment

The scoped analysis produced 7 additional label-consistent answers beyond witness-based abstention. Structural disagreements with Witness-Only Union numbered 0. The narrow language and reused inputs constrain the claim. The comparison establishes an empirical boundary for these artifacts. It cannot establish priority over other research or certify the architecture of an entire running system.

## 13. Reproduction

Use a Git checkout and the installed Python 3.12+ environment from the [repository guide](../../../docs/reproduction.md). Run at the repository root.

~~~powershell
python tools/run_completeness.py --verify
python tools/run_completeness.py --output workspaces/completeness-reproduction
python tools/index_results.py --check
~~~

Verification hashes the prior package and its inputs, then regenerates all tables, figures and the manifest in an isolated directory. The optional pin check uses existing local clones. The [release instructions](zenodo-release.md) describe an unpublished replication package.

## 14. Remaining limitations

The disagreement and transition ledgers permit case inspection. Independent review of the remaining declaration decisions, validation on withheld interventions and assessment of the cost assumptions remain open. None of the reported costs measures organizational expenditure.
