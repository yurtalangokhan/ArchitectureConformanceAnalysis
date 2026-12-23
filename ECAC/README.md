# ECAC

[Monorepo overview](../README.md) · [Independent descriptor checker](../IndependentDescriptorChecker/README.md)

ECAC (Evidence-Completeness-Aware Architecture Conformance) checks microservice architecture contracts using source code, deployment descriptors and OpenTelemetry traces. The study asks when these records justify a decision and when a missing observation should leave a contract unresolved.

**[Read the study report](results/report.md)** · [Browse the data](results/README.md) · [Reproduce the results](docs/reproduction.md) · [Evidence map](evidence/README.md)

## Findings

Naive Union, Witness-Only Union and evidence-completeness-aware conformance (ECAC) detected **18 of 33 controlled mutations** with all three evidence families. Naive Union decided 157 of 173 mutant contract checks and incorrectly reported satisfaction on 10 of 35 expected violations. ECAC decided 34 checks and made that error once. Witness-Only Union and ECAC agreed across all seven structural views. See the [measured comparison](results/study/completeness-v1/tables/primary.csv).

For explicitly declared dependencies, exhaustive inventories resolved [43 previously unknown decisions](results/study/completeness-v1/tables/coverage.csv). Seven agreed with author patch checks, including three removals. The remaining 36 assessments mapped to 18 distinct queries. The two design reviewers independently assigned SATISFIED to every query. The single category makes κ undefined and limits conclusions about correctness.

The [initial design ratings](results/study/expert-validation-v1/README.md) agree on 30 of 33 mutations. Both reviewers accepted 23 designs. Consensus adjudication covered seven joint revision requests and three disagreements. All ten [technical revisions](docs/expert-review-limitations.md) remain deferred. Earlier reports describe the review status at their release dates.

The [reviewed supplement](results/study/supplementary-reviewed-v1/README.md) preserves the primary results. The [empirical summary](docs/final-empirical-summary.md) separates the hypothetical changes to target expectations from the post-hoc analysis of the 23 jointly accepted designs.

## Experiments by system

Each system page links the historical and expanded studies by mutation ID. Its CSV includes paired and reference outcomes, patches and trace locations.

| System | Mutations | Combined results |
|---|---|---|
| OpenTelemetry Astronomy Shop | [AS-M01 – AS-M11](results/astronomy-shop/README.md) | [CSV](results/astronomy-shop/mutations.csv) |
| .NET eShop | [ES-M01 – ES-M11](results/eshop/README.md) | [CSV](results/eshop/mutations.csv) |
| TeaStore | [TS-M01 – TS-M11](results/teastore/README.md) | [CSV](results/teastore/mutations.csv) |

The [original analysis](results/real-experiments/master/pooled-results-discussion.md) pooled observations. The expanded study compares each mutant with its designated baseline. The 16 original mutations are part of the 33. Evidence views, repeated runs and additional declaration checks share those same cases.

## Installation

Use a Git checkout with the supplied [line-ending rules](.gitattributes) and Python 3.12 or newer. From the monorepo root, enter this project with `cd ECAC`. All commands and historical references to the repository root below use this project directory.

```sh
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. Install the package and verify the tables and offline analyses.

```sh
python -m pip install -e .
python tools/index_results.py --check
python tools/run_evaluation.py --verify
python tools/run_completeness.py --verify
python tools/supplementary_analysis.py --verify
python tools/reviewed_study.py --verify
```

Offline verification needs no upstream checkouts, Docker or Semgrep. Use a Git checkout so that the collector configuration has the exact line endings recorded during evidence acquisition.

<details>
<summary>Archived benchmark instructions and machine-verified summary</summary>

<!-- evaluation:start -->
## Paired structural evaluation

The [empirical package](results/study/evaluation-v1/report.md) evaluates the
[master suite](cases/study/evaluation-v1/master-suite.yaml) using paired baselines and mutants.
The two methods detected **18/33 mutations (54.5%)** with all evidence families. Naive Union and ECAC respectively returned incorrect satisfaction on 10/35 and 1/35 expected violations. Decision coverage was 157/173 (90.8%) and 34/173 (19.7%).

See the [trace sensitivity results](results/study/evaluation-v1/robustness-summary.csv),
[performance measurements](results/study/evaluation-v1/performance.md) and
[protocol and limitations](cases/study/evaluation-v1/method.md).
Verify the frozen release from the repository root or generate a fresh benchmark in a new directory.

```powershell
.\.venv\Scripts\python.exe tools/run_evaluation.py --verify
.\.venv\Scripts\python.exe tools/run_evaluation.py --output workspaces/evaluation-reproduction
```
<!-- evaluation:end -->

</details>

## Interpreting the results

A paired hit requires every expected structural edit and a newly observed violation of every target contract. Missing observations alone cannot establish removal. The [decision ledger](results/study/evaluation-v1/contract-decisions.csv) separates existing violations from changes. The [report](results/report.md) explains what the results establish and where the evidence remains incomplete.

For an example, follow [ES-M06](cases/study/acquisition-v1/eshop/ES-M06.yaml) from the [patch](mutations/patches/eshop/ES-M06.patch) through the [oracle](mutations/eshop/ES-M06.yaml) to the [eShop results](results/eshop/README.md). The deployment binding was removed while source code still described a potential call.

## Repository guide

| Directory | Contents |
|---|---|
| [results](results/) | Combined system tables, archived reports and publication artifacts |
| [cases](cases/) | [Subject pins](cases/subjects.lock.yaml), suites, acquisition profiles and study protocols |
| [evidence](evidence/) | Frozen observations, traces, execution records and separate synthetic fixtures |
| [mutations](mutations/) | Mutation definitions, reviewed implementations and patches |
| [contracts](contracts/) and [graphs](graphs/baseline/) | Original contracts and reference models. [Extension models](cases/study/ablation-v1/) are versioned separately |
| [src/archdrift](src/archdrift/) | CLI, adapters, graph reconstruction, contract evaluation and scoring |
| [tools](tools/), [rules](rules/) and [runtime](runtime/) | Offline replay, acquisition scripts, static analysis rules and collector configuration |
| [tests](tests/) | Unit tests, synthetic fixtures and empirical regressions |

## Development

```sh
python -m pip install -e ".[dev]" "ruff==0.16.8"
python -m pytest
python -m ruff check
python -m mypy src tests tools
```

The [reproduction guide](docs/reproduction.md) covers historical replay, the fixture CLI and optional acquisition tooling. Preserve published evidence and keep new working files under `workspaces/`.

## License

ECAC is released under the [MIT License](../LICENSE).
