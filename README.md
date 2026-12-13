# ArchitectureDrift

ArchitectureDrift is a Python research prototype for **multi-evidence architecture conformance**. It reconstructs service dependencies from deployment descriptors, source-static observations, and OpenTelemetry traces. It uses the resulting graphs to check architecture contracts and measure whether each evidence view detects controlled changes.

The empirical study evaluates **16 mutations across Astronomy Shop, eShop, and TeaStore**. Fused evidence detected **13 of 16** mutations, compared with **10 of 16** for Runtime and **6 of 16** for Non-Runtime. The repository includes the frozen inputs and an ICSA 2027 Results and Discussion draft. [Experiment results](#empirical-results) · [ICSA 2027 draft](results/real-experiments/master/icsa-2027-results-discussion.md)

## Quick start

Use Python **3.12 or newer** and run these commands from the repository root. Create a virtual environment with `python -m venv .venv`, then activate it with `source .venv/bin/activate` on Bash or `.venv\Scripts\Activate.ps1` on PowerShell.

```sh
python -m pip install -e .
archdrift run-suite --suite cases/real/master-suite.yaml --output results/experiment-suite
```

The command evaluates the checked-in evidence and prints the suite fingerprint and report paths. Replaying the frozen suite requires only Python and its package dependencies. Docker, Aspire, Maven, Semgrep, and the upstream repositories are used for acquiring new evidence.

Pass `--suite` explicitly for empirical runs. The CLI defaults to the [fixture suite](cases/suite.yaml), which is used for regression coverage. The [empirical master suite](cases/real/master-suite.yaml) explicitly lists the 16 real cases used in the study.

### Run one system

| System | Mutations | Suite definition |
|---|---:|---|
| Astronomy Shop | 6 | [astronomy-suite.yaml](cases/real/astronomy-suite.yaml) |
| eShop | 5 | [eshop-suite.yaml](cases/real/eshop-suite.yaml) |
| TeaStore | 5 | [teastore-suite.yaml](cases/real/teastore-suite.yaml) |

For example, evaluate eShop into its own output directory.

```sh
archdrift run-suite --suite cases/real/eshop-suite.yaml --output results/experiment-suite/eshop
```

### Regenerate the checked-in report set

The master suite runner checks that all three system suites contain their expected mutation sets. The first command writes the four standard reports in the master results directory. The second generates the paper draft from the same evaluation and checks it against the suite result JSON. [Master suite runner](tools/run_real_master_suite.py) · [Master results directory](results/real-experiments/master)

```sh
python tools/run_real_master_suite.py
python tools/run_real_master_suite.py --paper
```

| Output | Contents |
|---|---|
| [suite-report.md](results/real-experiments/master/suite-report.md) | Overall, per-system, and per-mutation results |
| [suite-summary.csv](results/real-experiments/master/suite-summary.csv) | One row per mutation and evidence view |
| [suite-result.json](results/real-experiments/master/suite-result.json) | Detailed graphs, evidence support, evaluations, and metrics |
| [suite-manifest.json](results/real-experiments/master/suite-manifest.json) | Case inventory, input SHA-256 digests, suite and implementation fingerprints |
| [ICSA 2027 Results and Discussion](results/real-experiments/master/icsa-2027-results-discussion.md) | Results tables, evidence complementarity, blind spots, and study limitations |

## How the evaluation works

1. Each case supplies a reference architecture, a contract set, and a mutation oracle. The oracle specifies the expected structural delta and violated contract IDs. [Case definitions](cases/real) · [Contracts](contracts) · [Mutation oracles](mutations)
2. The evaluator normalizes observations into canonical nodes and relations. Each reconstruction retains the evidence supporting its nodes and edges. [Adapters](src/archdrift/adapters) · [Graph and observation models](src/archdrift/model)
3. The evaluator reconstructs three views, checks contracts on each view, and compares observed structural changes with the oracle. [Experiment runner](src/archdrift/experiments/runner.py) · [Metrics implementation](src/archdrift/analysis/metrics.py)

| View | Inputs |
|---|---|
| **Non-Runtime** | Deployment and source-static observations, including Docker Compose and Aspire configuration |
| **Runtime** | OpenTelemetry trace observations from the recorded baseline and mutant runs |
| **Fused** | Normalized observations from the two input views, with their evidence support |

The graph supports `SERVICE`, `DATASTORE`, `BROKER`, `GATEWAY`, `REGISTRY`, and `EXTERNAL` nodes. Relations include `CALLS`, `READS_FROM`, `WRITES_TO`, `PUBLISHES_TO`, `SUBSCRIBES_TO`, `ROUTES_TO`, `DISCOVERS_VIA`, and `EXPOSES_TO`. Contracts cover forbidden and required relations, resource ownership, exposure, mediation, and communication mode. [Canonical graph types](src/archdrift/model/graph.py) · [Contract model](src/archdrift/model/contract.py)

For example, **ES-M01** adds a direct Basket API call to Catalog API. The eShop contract `ES-C001` forbids that relation. Runtime and Fused detect the violation in the recorded experiment. [ES-M01 case](cases/real/eshop/ES-M01.yaml) · [ES-M01 oracle](mutations/eshop/ES-M01.yaml) · [eShop contracts](contracts/eshop.yaml)

## Empirical results

A mutation is fully detected when the evaluator reports every contract violation listed in its oracle. Contract F1 and evaluability below are micro-aggregated across the suite. Evaluability measures the share of contract checks for which the reconstructed graph has enough information to return a verdict. [Results and metric definitions](results/real-experiments/master/icsa-2027-results-discussion.md)

| Evidence | Fully detected | Detection rate | Contract F1 | Contract evaluability |
|---|---:|---:|---:|---:|
| Non-Runtime | 6/16 | 37.50% | 0.545 | 100% |
| Runtime | 10/16 | 62.50% | 0.714 | 75.58% |
| Fused | 13/16 | 81.25% | 0.839 | 100% |

| System | Non-Runtime | Runtime | Fused |
|---|---:|---:|---:|
| Astronomy Shop | 2/6 | 4/6 | 5/6 |
| eShop | 2/5 | 3/5 | 4/5 |
| TeaStore | 2/5 | 3/5 | 4/5 |

Fusion recovered seven mutations seen only in Runtime and three seen only in Non-Runtime. The three deliberately gated M04 mutations remained undetected under the selected profiles and workloads. Runtime had the highest structural precision and F1, while Fused had the highest structural recall and contract F1. These results characterize the selected mutations, workloads, and instrumentation. [Detailed discussion](results/real-experiments/master/icsa-2027-results-discussion.md#discussion)

## Reproducibility and fresh evidence

The [subject lock](cases/subjects.lock.yaml) pins the upstream repositories. The [patches](mutations/patches) implement the mutations, and the [implementation manifest](mutations/implementation-manifest.yaml) links them to their oracles. The [frozen evidence](evidence/real/experiments) contains normalized Non-Runtime observations, baseline and mutant OTLP traces, and execution records. The master manifest records the bytes used by the evaluator. Git checkout rules preserve the line endings needed to reproduce those hashes. [Master manifest](results/real-experiments/master/suite-manifest.json) · [Git attributes](.gitattributes)

| Upstream system | Locked commit |
|---|---|
| OpenTelemetry Astronomy Shop | `6a89faba15c8097c4bd82bcc15d906ac70baccd9` |
| .NET eShop | `b4a40872005d4bb29e5b1fa1ff7e244143d39215` |
| TeaStore | `34b37f7e7be433ce72d5f9455e66922a13116749` |

To start a fresh evidence acquisition, acquire and verify the locked sources, then prepare a mutation worktree. This step requires Git and network access to the upstream repositories.

```sh
python tools/acquire_subjects.py acquire
python tools/acquire_subjects.py verify
python tools/prepare_mutant.py --mutation ES-M01
```

The system runners require additional local tooling and inputs. Use their `--help` output for arguments and the case profiles for deployment and source-static settings. Fresh captures, builds, and worktrees are local outputs under paths such as `results/runtime/`, `subjects/`, and `workspaces/`. [Astronomy Shop runner](tools/run_astronomy_runtime.py) · [eShop runner](tools/run_eshop_runtime_smoke.py) · [TeaStore runner](tools/run_teastore_runtime.py) · [Evidence profiles](cases/real-evidence.yaml)

## Repository layout

| Path | Purpose |
|---|---|
| [src/archdrift/](src/archdrift) | CLI, adapters, canonical models, conformance analysis, and reporting |
| [cases/real/](cases/real) | Empirical cases and suite definitions |
| [contracts/](contracts) and [graphs/baseline/](graphs/baseline) | Contract documents and reference architectures |
| [mutations/](mutations) | Mutation oracles, implementation manifest, and patches |
| [evidence/real/experiments/](evidence/real/experiments) | Frozen inputs and execution records for the real experiments |
| [tools/](tools), [runtime/](runtime), and [workloads/](workloads) | Evidence acquisition, experiment scripts, collector configuration, and workload definitions |
| [results/real-experiments/](results/real-experiments) | System-level and master suite reports |
| [tests/](tests) | Unit, fixture, and empirical regression tests |

## Development checks

```sh
python -m pip install -e ".[dev]"
python -m pytest
ruff check
mypy src tests tools
```

The [master suite regression test](tests/test_real_master_suite.py) checks the real case inventory, evidence paths, detection counts, and reproduction of the four standard reports. Synthetic fixtures exercise the evaluator separately from the empirical case list. [Fixture suite](cases/suite.yaml)

## License

The project metadata declares the MIT license. [Package metadata](pyproject.toml)
