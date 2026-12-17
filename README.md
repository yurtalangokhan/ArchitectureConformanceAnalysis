# ArchitectureDrift

ArchitectureDrift checks microservice architecture contracts using deployment descriptors, source code and OpenTelemetry traces. It compares **Naive Union** with **evidence-completeness-aware conformance (ECAC)**, which can leave a decision unknown when evidence is insufficient.

**[Browse all results](results/README.md)** · [Scoped completeness](results/jss/phase6-v1/report.md) · [Reproduction guide](docs/reproduction.md) · [Evidence map](evidence/README.md)

## JSS Phase 6

The [completeness study](results/jss/phase6-v1/report.md) compares ECAC with Witness-Only Union on the same paired inputs. Without certificates their verdicts agree on every expanded structural view. For separately bounded declarations, verified inventories resolve additional decisions, including the three [required binding removals](results/jss/phase6-v1/removal-analysis.md). The structural endpoint is unchanged.

Read the [risk and coverage analysis](results/jss/phase6-v1/break-even-analysis.md) alongside the [publication assessment](results/jss/phase6-v1/publication-readiness.md). Independent expert review is pending. After installation run `python tools/run_jss_phase6.py --verify` for offline validation.

## Experiments by system

Each system page brings the historical and current results together by mutation ID. Its CSV includes both methods, paired and reference outcomes, patches and trace locations.

| System | Mutations | Combined results |
|---|---|---|
| OpenTelemetry Astronomy Shop | [AS-M01 – AS-M11](results/astronomy-shop/README.md) | [CSV](results/astronomy-shop/mutations.csv) |
| .NET eShop | [ES-M01 – ES-M11](results/eshop/README.md) | [CSV](results/eshop/mutations.csv) |
| TeaStore | [TS-M01 – TS-M11](results/teastore/README.md) | [CSV](results/teastore/mutations.csv) |

The [original ICSA analysis](results/real-experiments/master/suite-report.md) pooled observations. The JSS evaluation pairs each mutant with its designated baseline. The historical cohort also appears in the expanded study. Count each mutation once across releases, evidence views and workload repeats.

## Installation

Use a Git checkout with the supplied [line-ending rules](.gitattributes) and Python 3.12 or newer. Run from the repository root.

```sh
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. Install the package and verify the combined tables.

```sh
python -m pip install -e .
python tools/index_results.py --check
```

The published evidence supports offline replay without upstream checkouts, Docker or Semgrep. The commands below use PowerShell. On other platforms use the activated environment's `python` command.

<!-- phase5:start -->
## JSS Phase 5

The [empirical package](results/jss/phase5-v1/report.md) evaluates the
[master suite](cases/jss/phase5-v1/master-suite.yaml) offline using paired baselines and mutants.
The two methods detected **18/33 mutations (54.5%)** with all evidence families. Naive Union and ECAC respectively returned incorrect satisfaction on 10/35 and 1/35 expected violations. Decision coverage was 157/173 (90.8%) and 34/173 (19.7%).

See the [trace sensitivity results](results/jss/phase5-v1/robustness-summary.csv),
[performance measurements](results/jss/phase5-v1/performance.md) and
[protocol and limitations](cases/jss/phase5-v1/method.md).
Verify the frozen release from the repository root or generate a fresh benchmark in a new directory.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase5.py --verify
.\.venv\Scripts\python.exe tools/run_jss_phase5.py --output workspaces/phase5-reproduction
```
<!-- phase5:end -->

## Interpreting the results

A paired hit requires every expected structural edit and a newly observed violation of every target contract. Missing observations alone cannot establish removal. The [decision ledger](results/jss/phase5-v1/contract-decisions.csv) separates existing violations from changes. The [analysis](results/jss/phase5-v1/report.md) reports errors alongside coverage and explains why the results from these controlled mutations have limited generality.

For an example, follow [ES-M06](cases/jss/phase4-v1/eshop/ES-M06.yaml) from the [patch](mutations/patches/eshop/ES-M06.patch) through the [oracle](mutations/eshop/ES-M06.yaml) to the [eShop results](results/eshop/README.md). The deployment binding was removed while source code still described a potential call.

## Repository guide

| Directory | Contents |
|---|---|
| [results](results/) | Combined system tables, archived reports and publication artifacts |
| [cases](cases/) | [Subject pins](cases/subjects.lock.yaml), suites, acquisition profiles and study protocols |
| [evidence](evidence/) | Frozen observations, traces, execution records and separate synthetic fixtures |
| [mutations](mutations/) | Mutation definitions, reviewed implementations and patches |
| [contracts](contracts/) and [graphs](graphs/baseline/) | Original contracts and reference models. [Extension models](cases/jss/phase3-v1/) are versioned separately |
| [src/archdrift](src/archdrift/) | CLI, adapters, graph reconstruction, contract evaluation and scoring |
| [tools](tools/), [rules](rules/) and [runtime](runtime/) | Offline replay, acquisition scripts, static analysis rules and collector configuration |
| [tests](tests/) | Unit tests, synthetic fixtures and empirical regressions |

## Development

```sh
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check
python -m mypy src tests tools
```

The [reproduction guide](docs/reproduction.md) covers historical replay, the fixture CLI and optional acquisition tooling. Preserve published evidence and keep new working files under `workspaces/`.

## License

ArchitectureDrift is released under the [MIT License](LICENSE).
