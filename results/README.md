# Experiment results

[Scoped completeness](jss/phase6-v1/report.md) · [Paired evaluation](jss/phase5-v1/report.md) · [All mutations](jss/phase5-v1/mutation-catalog.csv) · [Reproduction guide](../docs/reproduction.md) · [Evidence map](../evidence/README.md)

## Browse by system

Each system directory brings the original study and the expanded evaluation together. The CSV has one row per mutation. Its file paths are relative to the repository root.

| System | Combined results | CSV | Original reports |
|---|---|---|---|
| OpenTelemetry Astronomy Shop | [AS-M01 through AS-M11](astronomy-shop/README.md) | [Download](astronomy-shop/mutations.csv) | [ICSA archive](real-experiments/astronomy-shop/) |
| .NET eShop | [ES-M01 through ES-M11](eshop/README.md) | [Download](eshop/mutations.csv) | [ICSA archive](real-experiments/eshop/) |
| TeaStore | [TS-M01 through TS-M11](teastore/README.md) | [Download](teastore/mutations.csv) | [ICSA archive](real-experiments/teastore/) |

**Count each mutation once.** Columns describe different evaluations of overlapping cases. A blank historical CSV cell or a dash in a table indicates a case outside that release. A miss is a scored outcome. An unknown contract verdict is a separate decision state.

## Release guide

| Release | Scope | Report | Data behind the report |
|---|---|---|---|
| JSS 6 v1 | Witness-only comparison and bounded declarations | [Completeness study](jss/phase6-v1/report.md) · [Readiness](jss/phase6-v1/publication-readiness.md) | [Agreement](jss/phase6-v1/method-agreement.csv) · [Proofs](jss/phase6-v1/completeness-certificates.jsonl) · [Manifest](jss/phase6-v1/manifest.json) |
| JSS 5 v1 | Paired evaluation of the complete corpus | [Empirical analysis](jss/phase5-v1/report.md) | [Per mutation](jss/phase5-v1/per-mutation.csv) · [Metrics](jss/phase5-v1/metrics.csv) · [Manifest](jss/phase5-v1/manifest.json) |
| JSS 4 v2 | TeaStore supplement and expanded inventory | [TS-M11](jss/phase4-v2/report.md) | [Inventory](jss/phase4-v2/inventory.csv) · [Attempts](jss/phase4-v2/attempts.json) |
| JSS 4 v1 | First extension campaign | [Acquisition and outcomes](jss/phase4-v1/report.md) | [Inventory](jss/phase4-v1/inventory.csv) · [Attempts](jss/phase4-v1/attempts.json) · [Controls](jss/phase4-v1/controls.csv) |
| JSS 3 v1 | Historical pairs with original and expanded source acquisition | [Ablations](jss/phase3-v1/ablations.md) | [Views](jss/phase3-v1/ablations.csv) · [Design catalog](jss/phase3-v1/corpus.csv) |
| JSS 2 v1 | Decision rules on the historical cohort | [Comparison](jss/phase2-v1/comparison.md) | [Metrics](jss/phase2-v1/comparison.csv) · [Assessments](jss/phase2-v1/assessments.json) |
| JSS 1 v1 | Historical role separation and attribution | [Validity review](jss/phase1-v1/empirical-validity-report.md) | [Paired results](jss/phase1-v1/paired-mutation-summary.csv) · [Baseline violations](jss/phase1-v1/baseline-violations.csv) |
| ICSA | Original pooled analysis | [Master report](real-experiments/master/suite-report.md) · [Discussion](real-experiments/master/icsa-2027-results-discussion.md) | [Summary](real-experiments/master/suite-summary.csv) · [Manifest](real-experiments/master/suite-manifest.json) |

The system indexes use ICSA's fused target matches, Phase 1's fused observed matches, Phase 3's expanded full view and Phase 5's two primary paired outcomes. Phase 2 evaluates contract decisions. Phase 4 records acquisition and validation. Their distinct units are available in the release guide.

ICSA pooled historical observations. Phase 5 compares each mutant with its designated baseline and requires all expected edits and all newly observed target violations. A reference match can include a violation already present at baseline. Only additions with sufficient matched declaration evidence qualify as confirmed declarations. The [method](../cases/jss/phase5-v1/method.md) defines the denominators and attribution limits.

## Inspect the completeness study

Phase 6 keeps structural decisions, eligible declaration checks, reviewed removals and synthetic controls separate. The system CSVs retain their original structural results.

| Question | Files |
|---|---|
| Does abstention explain the original ECAC results? | [Methods](jss/phase6-v1/witness-only-comparison.csv) · [Disagreements](jss/phase6-v1/method-disagreements.csv) |
| Which scopes justify absence? | [Validation](jss/phase6-v1/certificate-validation.csv) · [Rejections](jss/phase6-v1/certificate-rejections.csv) · [Impact](jss/phase6-v1/completeness-impact.csv) |
| How do declaration and runtime claims differ? | [Removal analysis](jss/phase6-v1/removal-analysis.md) · [Examples](jss/phase6-v1/representative-cases.md) |
| How does abstention affect decision utility? | [Risk and coverage](jss/phase6-v1/risk-coverage.svg) · [Costs](jss/phase6-v1/decision-utility.svg) · [Break-even conditions](jss/phase6-v1/break-even-analysis.md) |
| What is still pending? | [Review status](jss/phase6-v1/ground-truth-review-status.md) · [Replication deposit instructions](jss/phase6-v1/zenodo-release.md) |

## Inspect the Phase 5 structural study

| Question | Files |
|---|---|
| What was changed and verified? | [Review ledger](jss/phase5-v1/ground-truth-review.csv) · [Evidence inventory](jss/phase5-v1/evidence-inventory.csv) · [Acquisition attempts](jss/phase5-v1/acquisition-attempts.csv) |
| Which evidence supports each verdict? | [Decisions](jss/phase5-v1/contract-decisions.csv) · [Witnesses](jss/phase5-v1/witnesses.json) |
| Which evidence families contribute? | [Seven views](jss/phase5-v1/ablations.csv) · [Complementarity](jss/phase5-v1/complementarity.csv) · [Paired comparisons](jss/phase5-v1/paired-comparisons.csv) |
| What happens with less runtime evidence? | [Trace retention](jss/phase5-v1/robustness-summary.csv) · [Derived inputs](jss/phase5-v1/derived/) · [Separate workload runs](jss/phase5-v1/workload-runs.csv) |
| What does replay cost? | [Performance](jss/phase5-v1/performance.md) · [Measurements](jss/phase5-v1/performance.csv) · [Environment](jss/phase5-v1/environment.json) |
| Which tables can I use? | [CSV](jss/phase5-v1/tables/) · [LaTeX](jss/phase5-v1/tables.tex) |

## Verify the indexes

The archived reports retain their original paths because later releases verify their hashes. The [index builder](../tools/index_results.py) reads only published tables. Run from the repository root with Python 3.12 or newer.

```sh
python tools/index_results.py --check
```

Omit `--check` to rebuild only the three system pages and their CSV files. Use the [offline workflow](../docs/reproduction.md) to verify the underlying study.
