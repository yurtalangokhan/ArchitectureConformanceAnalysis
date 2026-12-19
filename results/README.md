# Study data and supporting analyses

**[Read the integrated report](report.md)** · [All mutations](study/evaluation-v1/mutation-catalog.csv) · [Reproduction guide](../docs/reproduction.md) · [Evidence map](../evidence/README.md)

## Browse by system

Each system directory brings the original study and the expanded evaluation together. The CSV has one row per mutation. Its file paths are relative to the repository root.

| System | Combined results | CSV | Original reports |
|---|---|---|---|
| OpenTelemetry Astronomy Shop | [AS-M01 through AS-M11](astronomy-shop/README.md) | [Download](astronomy-shop/mutations.csv) | [Pooled results](real-experiments/astronomy-shop/) |
| .NET eShop | [ES-M01 through ES-M11](eshop/README.md) | [Download](eshop/mutations.csv) | [Pooled results](real-experiments/eshop/) |
| TeaStore | [TS-M01 through TS-M11](teastore/README.md) | [Download](teastore/mutations.csv) | [Pooled results](real-experiments/teastore/) |

**Count each mutation once.** Columns describe different evaluations of overlapping cases. A blank historical CSV cell or a dash in a table indicates a case outside that release. A miss is a scored outcome. An unknown contract verdict is a separate decision state.

## Data sources

| Analysis | Scope | Archived documentation | Supporting data |
|---|---|---|---|
| Decision semantics | Witness-only comparison and bounded declarations | [Completeness study](study/completeness-v1/report.md) · [Readiness](study/completeness-v1/publication-readiness.md) | [Agreement](study/completeness-v1/method-agreement.csv) · [Proofs](study/completeness-v1/completeness-certificates.jsonl) · [Manifest](study/completeness-v1/manifest.json) |
| Structural conformance | Paired evaluation of the complete corpus | [Empirical analysis](study/evaluation-v1/report.md) | [Per mutation](study/evaluation-v1/per-mutation.csv) · [Metrics](study/evaluation-v1/metrics.csv) · [Manifest](study/evaluation-v1/manifest.json) |
| Supplementary pair | TeaStore supplement and expanded inventory | [TS-M11](study/acquisition-v2/report.md) | [Inventory](study/acquisition-v2/inventory.csv) · [Attempts](study/acquisition-v2/attempts.json) |
| Acquisition | First extension campaign | [Acquisition and outcomes](study/acquisition-v1/report.md) | [Inventory](study/acquisition-v1/inventory.csv) · [Attempts](study/acquisition-v1/attempts.json) · [Controls](study/acquisition-v1/controls.csv) |
| Source coverage | Historical pairs with original and expanded source acquisition | [Ablations](study/ablation-v1/ablations.md) | [Views](study/ablation-v1/ablations.csv) · [Design catalog](study/ablation-v1/corpus.csv) |
| Historical contract checks | Decision rules on the historical cohort | [Comparison](study/contracts-v1/comparison.md) | [Metrics](study/contracts-v1/comparison.csv) · [Assessments](study/contracts-v1/assessments.json) |
| Baseline audit | Historical role separation and attribution | [Validity review](study/baseline-v1/empirical-validity-report.md) | [Paired results](study/baseline-v1/paired-mutation-summary.csv) · [Baseline violations](study/baseline-v1/baseline-violations.csv) |
| Historical comparison | Original pooled analysis | [Master report](real-experiments/master/suite-report.md) · [Discussion](real-experiments/master/pooled-results-discussion.md) | [Summary](real-experiments/master/suite-summary.csv) · [Manifest](real-experiments/master/suite-manifest.json) |

In each system CSV, `pooled_fused` gives the historical target match using pooled evidence. `paired_original` and `paired_expanded` give the historical paired results before and after expanding source acquisition. The `naive_union_` and `ecac_` columns cover all cases using the expanded profile. Each method has separate fields for detection, reference match, confirmed declaration and the number of definitive and total contract checks.

The full evaluation compares each mutant with its designated baseline and requires all expected edits and all newly observed target violations. A reference match can include a violation already present at baseline. Only additions with sufficient matched declaration evidence qualify as confirmed declarations. The [method](../cases/study/evaluation-v1/method.md) defines the denominators and attribution limits.

## Inspect the completeness study

Structural decisions, eligible declaration checks, reviewed removals and synthetic controls have separate denominators. Only structural results contribute to paired detection in the system CSVs.

| Question | Files |
|---|---|
| Does abstention explain the original ECAC results? | [Methods](study/completeness-v1/witness-only-comparison.csv) · [Disagreements](study/completeness-v1/method-disagreements.csv) |
| Which scopes justify absence? | [Validation](study/completeness-v1/certificate-validation.csv) · [Rejections](study/completeness-v1/certificate-rejections.csv) · [Impact](study/completeness-v1/completeness-impact.csv) |
| How do declaration and runtime claims differ? | [Removal analysis](study/completeness-v1/removal-analysis.md) · [Examples](study/completeness-v1/representative-cases.md) |
| How does abstention affect decision utility? | [Risk and coverage](study/completeness-v1/risk-coverage.svg) · [Costs](study/completeness-v1/decision-utility.svg) · [Break-even conditions](study/completeness-v1/break-even-analysis.md) |
| What is still pending? | [Initial design ratings](study/expert-validation-v1/README.md) · [Current validation and sensitivity](study/supplementary-v1/README.md) · [Earlier review notice](study/completeness-v1/ground-truth-review-status.md) · [Deposit draft](study/completeness-v1/zenodo-release.md) |

## Inspect the structural study

| Question | Files |
|---|---|
| What was changed and verified? | [Review ledger](study/evaluation-v1/ground-truth-review.csv) · [Evidence inventory](study/evaluation-v1/evidence-inventory.csv) · [Acquisition attempts](study/evaluation-v1/acquisition-attempts.csv) |
| Which evidence supports each verdict? | [Decisions](study/evaluation-v1/contract-decisions.csv) · [Witnesses](study/evaluation-v1/witnesses.json) |
| Which evidence families contribute? | [Seven views](study/evaluation-v1/ablations.csv) · [Complementarity](study/evaluation-v1/complementarity.csv) · [Paired comparisons](study/evaluation-v1/paired-comparisons.csv) |
| What happens with less runtime evidence? | [Trace retention](study/evaluation-v1/robustness-summary.csv) · [Derived inputs](study/evaluation-v1/derived/) · [Separate workload runs](study/evaluation-v1/workload-runs.csv) |
| What does replay cost? | [Performance](study/evaluation-v1/performance.md) · [Measurements](study/evaluation-v1/performance.csv) · [Environment](study/evaluation-v1/environment.json) |
| Which tables can I use? | [CSV](study/evaluation-v1/tables/) · [LaTeX](study/evaluation-v1/tables.tex) |

## Verify the indexes

The [integrated report](report.md) combines the findings by research question. The underlying versioned reports and their manifests remain available for byte-level verification. Directory names and script names are stable reproduction identifiers. The [index builder](../tools/index_results.py) reads only published tables. Run from the repository root with Python 3.12 or newer.

```sh
python tools/index_results.py --check
```

Omit `--check` to rebuild only the three system pages and their CSV files. Use the [offline workflow](../docs/reproduction.md) to verify the underlying study.
