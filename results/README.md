# Study data and supporting analyses

**[Read the integrated report](report.md)** · [All mutations](jss/phase5-v1/mutation-catalog.csv) · [Reproduction guide](../docs/reproduction.md) · [Evidence map](../evidence/README.md)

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
| Decision semantics | Witness-only comparison and bounded declarations | [Completeness study](jss/phase6-v1/report.md) · [Readiness](jss/phase6-v1/publication-readiness.md) | [Agreement](jss/phase6-v1/method-agreement.csv) · [Proofs](jss/phase6-v1/completeness-certificates.jsonl) · [Manifest](jss/phase6-v1/manifest.json) |
| Structural conformance | Paired evaluation of the complete corpus | [Empirical analysis](jss/phase5-v1/report.md) | [Per mutation](jss/phase5-v1/per-mutation.csv) · [Metrics](jss/phase5-v1/metrics.csv) · [Manifest](jss/phase5-v1/manifest.json) |
| Supplementary pair | TeaStore supplement and expanded inventory | [TS-M11](jss/phase4-v2/report.md) | [Inventory](jss/phase4-v2/inventory.csv) · [Attempts](jss/phase4-v2/attempts.json) |
| Acquisition | First extension campaign | [Acquisition and outcomes](jss/phase4-v1/report.md) | [Inventory](jss/phase4-v1/inventory.csv) · [Attempts](jss/phase4-v1/attempts.json) · [Controls](jss/phase4-v1/controls.csv) |
| Source coverage | Historical pairs with original and expanded source acquisition | [Ablations](jss/phase3-v1/ablations.md) | [Views](jss/phase3-v1/ablations.csv) · [Design catalog](jss/phase3-v1/corpus.csv) |
| Historical contract checks | Decision rules on the historical cohort | [Comparison](jss/phase2-v1/comparison.md) | [Metrics](jss/phase2-v1/comparison.csv) · [Assessments](jss/phase2-v1/assessments.json) |
| Baseline audit | Historical role separation and attribution | [Validity review](jss/phase1-v1/empirical-validity-report.md) | [Paired results](jss/phase1-v1/paired-mutation-summary.csv) · [Baseline violations](jss/phase1-v1/baseline-violations.csv) |
| Historical comparison | Original pooled analysis | [Master report](real-experiments/master/suite-report.md) · [Discussion](real-experiments/master/pooled-results-discussion.md) | [Summary](real-experiments/master/suite-summary.csv) · [Manifest](real-experiments/master/suite-manifest.json) |

In each system CSV, `pooled_fused` gives the historical target match using pooled evidence. `paired_original` and `paired_expanded` give the historical paired results before and after expanding source acquisition. The `naive_union_` and `ecac_` columns cover all cases using the expanded profile. Each method has separate fields for detection, reference match, confirmed declaration and the number of definitive and total contract checks.

The full evaluation compares each mutant with its designated baseline and requires all expected edits and all newly observed target violations. A reference match can include a violation already present at baseline. Only additions with sufficient matched declaration evidence qualify as confirmed declarations. The [method](../cases/jss/phase5-v1/method.md) defines the denominators and attribution limits.

## Inspect the completeness study

Structural decisions, eligible declaration checks, reviewed removals and synthetic controls have separate denominators. Only structural results contribute to paired detection in the system CSVs.

| Question | Files |
|---|---|
| Does abstention explain the original ECAC results? | [Methods](jss/phase6-v1/witness-only-comparison.csv) · [Disagreements](jss/phase6-v1/method-disagreements.csv) |
| Which scopes justify absence? | [Validation](jss/phase6-v1/certificate-validation.csv) · [Rejections](jss/phase6-v1/certificate-rejections.csv) · [Impact](jss/phase6-v1/completeness-impact.csv) |
| How do declaration and runtime claims differ? | [Removal analysis](jss/phase6-v1/removal-analysis.md) · [Examples](jss/phase6-v1/representative-cases.md) |
| How does abstention affect decision utility? | [Risk and coverage](jss/phase6-v1/risk-coverage.svg) · [Costs](jss/phase6-v1/decision-utility.svg) · [Break-even conditions](jss/phase6-v1/break-even-analysis.md) |
| What is still pending? | [Review status](jss/phase6-v1/ground-truth-review-status.md) · [Replication deposit instructions](jss/phase6-v1/zenodo-release.md) |

## Inspect the structural study

| Question | Files |
|---|---|
| What was changed and verified? | [Review ledger](jss/phase5-v1/ground-truth-review.csv) · [Evidence inventory](jss/phase5-v1/evidence-inventory.csv) · [Acquisition attempts](jss/phase5-v1/acquisition-attempts.csv) |
| Which evidence supports each verdict? | [Decisions](jss/phase5-v1/contract-decisions.csv) · [Witnesses](jss/phase5-v1/witnesses.json) |
| Which evidence families contribute? | [Seven views](jss/phase5-v1/ablations.csv) · [Complementarity](jss/phase5-v1/complementarity.csv) · [Paired comparisons](jss/phase5-v1/paired-comparisons.csv) |
| What happens with less runtime evidence? | [Trace retention](jss/phase5-v1/robustness-summary.csv) · [Derived inputs](jss/phase5-v1/derived/) · [Separate workload runs](jss/phase5-v1/workload-runs.csv) |
| What does replay cost? | [Performance](jss/phase5-v1/performance.md) · [Measurements](jss/phase5-v1/performance.csv) · [Environment](jss/phase5-v1/environment.json) |
| Which tables can I use? | [CSV](jss/phase5-v1/tables/) · [LaTeX](jss/phase5-v1/tables.tex) |

## Verify the indexes

The [integrated report](report.md) combines the findings by research question. The underlying versioned reports and their manifests remain available for byte-level verification. Directory names and script names are stable reproduction identifiers. The [index builder](../tools/index_results.py) reads only published tables. Run from the repository root with Python 3.12 or newer.

```sh
python tools/index_results.py --check
```

Omit `--check` to rebuild only the three system pages and their CSV files. Use the [offline workflow](../docs/reproduction.md) to verify the underlying study.
