# ArchitectureDrift

ArchitectureDrift is a Python research prototype for **multi-evidence architecture conformance**. It reconstructs service dependencies from deployment descriptors, source-static observations, and OpenTelemetry traces. It uses the resulting graphs to check architecture contracts and measure whether each evidence view detects controlled changes.

The [JSS Phase 1 report](results/jss/phase1-v1/empirical-validity-report.md) reanalyses the original 16 mutations in Astronomy Shop, eShop and TeaStore. Fused evidence shows 13 newly observed oracle matches. Six have a confirmed new declaration within the acquisition profile. The remaining seven depend on observations from finite runtime traces. The [historical ICSA results](results/real-experiments/master/) retain their original pooled evidence and metrics.

## JSS Phase 4

The [current suite](cases/jss/phase4-v2/master-suite.yaml) has **33 unique mutations**, 11 each for OpenTelemetry Astronomy Shop, .NET eShop and TeaStore. The [inventory](results/jss/phase4-v2/inventory.csv) preserves all 32 cases from the [first release](results/jss/phase4-v1/report.md) and adds [TS-M11](cases/jss/phase4-v2/teastore/TS-M11.yaml). Baselines, repetitions, retries and controls are separate from this count.

Like AS-M11 and ES-M11, TS-M11 introduces a service endpoint through deployment configuration. The [protocol](cases/jss/phase4-v2/protocol.yaml) specifies one fresh unpatched TeaStore execution and one mutant execution under the standard workload. The [report](results/jss/phase4-v2/report.md) separates the declared dependency from source and runtime observations.

Verify both releases and recompute the TS-M11 comparison offline from the repository root. The verification uses the frozen artifacts and requires no Docker daemon or subject checkout.

```powershell
.\.venv\Scripts\python.exe tools/freeze_jss_phase4_v2.py
Get-Content results/jss/phase4-v2/report.md -Encoding utf8
```

## JSS Phase 3

The [versioned roster](results/jss/phase3-v1/corpus.csv) links 32 specifications to patches and pinned subjects. The [offline ablation report](results/jss/phase3-v1/ablations.md) scores the 16 historical pairs. The [16 new designs](mutations/jss/phase3-v1/implementation-manifest.yaml) have separate reference graphs and contracts. Their [review records](cases/jss/phase3-v1/ground-truth-review.yaml) identify the intended claim, source locations, proposed validation and remaining uncertainty. No execution outcome is assigned to these designs.

Run the offline analysis with the project installed. It reads the frozen Phase 1 inputs and [expanded source snapshots](evidence/jss/phase3-v1/). It needs no subject checkout, scanner or runtime.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase3.py
Get-Content results/jss/phase3-v1/ablations.md -Encoding utf8
```

With all three clean pinned checkouts under `subjects/`, add `--verify-checkouts` to check the commits, source anchors and applicability of all 32 patches. These checks cannot establish a successful build, workload or intervention. For optional offline source reacquisition, run `python tools/acquire_jss_phase3.py` with Git, Docker Compose config and Semgrep 1.178.0 on PATH. It uses temporary local clones, applies only historical patches there and compares existing snapshots byte for byte. It starts no containers. Changes to [locked specifications](cases/jss/phase3-v1/specifications.lock.json) require a separate version.

### What the source comparison measures

The [original profile](cases/real-evidence.yaml) has no TeaStore source roots. The [expanded profile](cases/jss/phase3-v1/expanded-v1.yaml) adds Java scanning and broadens the Astronomy Shop and eShop source roots. Only source observations change between profiles. A source target can depend on a configuration binding during resolution. Selecting source evidence alone filters the resulting support records and does not imply that resolution was independent of configuration.

The [paired results](results/jss/phase3-v1/ablations.csv) retain all seven nonempty evidence combinations for each profile. Missing inputs exclude the affected view from scoring. On the 11 common pairs, both profiles matched 9 with all three inputs. On the 16 pairs with expanded source evidence, Deployment plus Runtime and the three-input view both matched 13. Six matches had a confirmed new declaration within the compared descriptors. The [contract comparison](results/jss/phase3-v1/comparison.csv) uses available mutant contract instances as its denominator and preserves unknown verdicts.

The expanded profile still misses all three gated M04 changes. The [.NET rule](rules/semgrep/packs/dotnet-http.yaml) looks for typed HTTP client registrations. [AS-M04](mutations/patches/astronomy-shop/AS-M04.patch) creates a gRPC channel and [ES-M04](mutations/patches/eshop/ES-M04.patch) initializes a client directly. [TS-M04](mutations/patches/teastore/TS-M04.patch) passes a named constant to the URL constructor, outside the [Java rule's](rules/semgrep/packs/java-http.yaml) literal URL pattern. A separate [AS-M02 finding](evidence/jss/phase3-v1/astronomy-shop/AS-M02/acquisition.json) has an unresolved target expression. It supplies no source edge. Its deployment declaration remains visible.

## JSS Phase 2

The [offline comparison](results/jss/phase2-v1/comparison.md) evaluates Naive Union and evidence-completeness-aware conformance (ECAC) on the same 16 frozen pairs. The [decision rules and metrics](docs/research/evidence-completeness.md) explain when missing evidence leaves a claim unknown and which historical labels can be scored.

Run the comparison from the repository root with the existing Python environment.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase2.py
Get-Content results/jss/phase2-v1/comparison.md -Encoding utf8
```

## JSS Phase 1

From the repository root, use Python 3.12+ with the project installed. These PowerShell commands read the [explicit evidence roles](cases/jss/phase1-v1.yaml), [recovered baseline snapshots](evidence/jss/phase1-v1/) and frozen captures. They run no subjects and require no upstream checkout.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase1.py
Get-Content results/jss/phase1-v1/empirical-validity-report.md -Encoding utf8
```

The [inventory](results/jss/phase1-v1/evidence-inventory.json) records SHA-256 checks, missing inputs, shared traces and execution limitations. The [paired JSON](results/jss/phase1-v1/paired-mutation-results.json), [summary](results/jss/phase1-v1/paired-mutation-summary.csv) and [baseline violations](results/jss/phase1-v1/baseline-violations.csv) distinguish reference discrepancies, observed changes and oracle matches. The [manual review](cases/jss/reference-review.yaml) only annotates discrepancies.

Optional offline reacquisition requires the three clean locked checkouts under `subjects/`, Docker Compose config and Semgrep 1.178.0 on PATH. It uses the original [profiles](cases/real-evidence.yaml) and compares existing JSS snapshots byte for byte without replacing them. It does not start containers or workloads.

```powershell
.\.venv\Scripts\Activate.ps1
python tools/acquire_subjects.py verify
python tools/acquire_jss_baselines.py
```

## Quick start

Use Python **3.12 or newer** and run these commands from the repository root. Create a virtual environment with `python -m venv .venv`, then activate it with `source .venv/bin/activate` on Bash or `.venv\Scripts\Activate.ps1` on PowerShell.

```sh
python -m pip install -e .
archdrift run-suite --suite cases/real/master-suite.yaml --output results/experiment-suite
```

The standard CLI evaluates mutant evidence against the reference and prints the suite fingerprint and report paths. Use the JSS runner above for paired attribution. Historical replay requires only Python and its package dependencies. Docker, Aspire, Maven, Semgrep, and the upstream repositories are used for acquiring new evidence.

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

### Replay the historical reports

The [master suite runner](tools/run_real_master_suite.py) verifies input hashes and the historical fingerprint, then renders the archived views into `results/experiment-suite/legacy/`. The original [master reports](results/real-experiments/master) remain untouched. The optional paper draft describes the historical analysis.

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
| **Runtime** | OpenTelemetry observations from one role at a time in paired analysis |
| **Fused** | Normalized observations from the two input views, with their evidence support |

The graph supports `SERVICE`, `DATASTORE`, `BROKER`, `GATEWAY`, `REGISTRY`, and `EXTERNAL` nodes. Relations include `CALLS`, `READS_FROM`, `WRITES_TO`, `PUBLISHES_TO`, `SUBSCRIBES_TO`, `ROUTES_TO`, `DISCOVERS_VIA`, and `EXPOSES_TO`. Contracts cover forbidden and required relations, resource ownership, exposure, mediation, and communication mode. [Canonical graph types](src/archdrift/model/graph.py) · [Contract model](src/archdrift/model/contract.py)

For example, **ES-M01** adds a direct Basket API call to Catalog API. The eShop contract `ES-C001` forbids that relation. Runtime and Fused detect the violation in the recorded experiment. [ES-M01 case](cases/real/eshop/ES-M01.yaml) · [ES-M01 oracle](mutations/eshop/ES-M01.yaml) · [eShop contracts](contracts/eshop.yaml)

## Historical empirical results

The archived analysis pooled baseline and mutant traces. These historical metrics measure agreement with that procedure. See the [JSS results](results/jss/phase1-v1/empirical-validity-report.md) for paired analysis.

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

For authorized future acquisitions, acquire and verify the locked sources, then prepare a mutation worktree. Preserve the original 16 captures and do not repeat their runtime experiments. This step requires Git and network access to the upstream repositories.

```sh
python tools/acquire_subjects.py acquire
python tools/acquire_subjects.py verify
python tools/prepare_mutant.py --mutation ES-M06
```

The system runners accept fresh executions only for the JSS extension. They validate the workload and capture before writing separate detector diagnostics. A missed relation is retained, including when a removal cannot be inferred from a finite trace. Use each runner's `--help` output for additional local tooling and inputs. Fresh captures, builds, and worktrees are local outputs under paths such as `results/runtime/`, `subjects/`, and `workspaces/`. [Astronomy Shop runner](tools/run_astronomy_runtime.py) · [eShop runner](tools/run_eshop_runtime_smoke.py) · [TeaStore runner](tools/run_teastore_runtime.py) · [Evidence profiles](cases/jss/phase3-v1/expanded-v1.yaml)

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

ArchitectureDrift is released under the MIT License. [License text](LICENSE)
