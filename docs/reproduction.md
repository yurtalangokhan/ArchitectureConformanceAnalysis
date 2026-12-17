# Reproducing ArchitectureDrift

[Installation](../README.md#installation) · [Study report](../results/report.md) · [Results by system](../results/README.md) · [Evidence inventory](../evidence/README.md)

## Checkout and input integrity

Use a Git checkout on Linux, macOS and Windows. The [attributes](../.gitattributes) specify the byte representation required by the capture records. In particular, `runtime/astronomy/otelcol-capture.yml` uses CRLF in the working tree even with `core.autocrlf=false`. The acquisition record checks the SHA-256 of those exact bytes. Source archives and automatic editor conversions can change them.

```sh
git ls-files --eol -- runtime/astronomy/otelcol-capture.yml
```

Expect `i/lf`, `w/crlf` and `text eol=crlf`. An existing working tree may retain its old line endings after an attributes update. A fresh clone applies the rule automatically. Preserve local edits and the archived hashes when diagnosing a mismatch.

## Scoped completeness and validity

The [declaration study](../results/jss/phase6-v1/report.md) uses the existing frozen pairs and [verified declarations](../evidence/jss/phase6-v1/README.md). After installation, run from the repository root.

```powershell
python tools/run_jss_phase6.py --verify
python tools/run_jss_phase6.py --output workspaces/phase6-reproduction
python tools/index_results.py --check
```

The first command validates the earlier release, the pinned inputs and the entire new package by independent offline replay. The second requires a new output directory. With no arguments the runner verifies an existing release or builds a missing one. The seven structural evidence views use the same paired observations as the primary evaluation. The bounded declaration results use their own denominators.

Optional `python tools/phase6_pins.py` also checks recovery against the three existing local Git object stores. It runs no builds. For independent review use only the [blind packet procedure](../results/jss/phase6-v1/ground-truth-review-status.md). Keep submissions private. The [release metadata](../results/jss/phase6-v1/zenodo-metadata.json) is a draft.

## Paired structural evaluation

From the repository root, use an installed Python 3.12+ environment. The commands below work in PowerShell and Bash with the virtual environment active.

```sh
python tools/index_results.py --check
python tools/run_jss_phase5.py --verify
```

The first check rebuilds the combined tables in memory. The second verifies the design, code and input hashes, reconstructs the role-specific graphs, replays decisions and trace masks, and checks the generated reports against the [manifest](../results/jss/phase5-v1/manifest.json). It verifies archived timing records by hash. No subject checkout, Docker daemon or network connection is needed for this replay.

To collect new offline timings, choose a directory that does not yet exist.

```sh
python tools/run_jss_phase5.py --output workspaces/phase5-reproduction
```

Compare the substantive digest with the published release. Timing, peak memory and machine metadata can differ across invocations. The [environment record](../results/jss/phase5-v1/environment.json) documents the measured versions. The [protocol](../cases/jss/phase5-v1/method.md) describes scoring, shared baselines, repeated runs, uncertainty and limitations.

## Earlier releases

The optional commands below reproduce the individual analyses. The baseline audit, historical contract comparison and source ablation scripts write to their original report directories. Use a disposable checkout for those scripts. Acquisition verification and the two offline verification commands leave archived files in place.

### Acquisition and corpus verification

The [expanded suite](../cases/jss/phase4-v2/master-suite.yaml) has **33 unique mutations**, 11 each for OpenTelemetry Astronomy Shop, .NET eShop and TeaStore. The [inventory](../results/jss/phase4-v2/inventory.csv) preserves all 32 cases from the [first release](../results/jss/phase4-v1/report.md) and adds [TS-M11](../cases/jss/phase4-v2/teastore/TS-M11.yaml). Baselines, repetitions, retries and controls are separate from this count.

Like AS-M11 and ES-M11, TS-M11 introduces a service endpoint through deployment configuration. The [protocol](../cases/jss/phase4-v2/protocol.yaml) specifies one fresh unpatched TeaStore execution and one mutant execution under the standard workload. The [report](../results/jss/phase4-v2/report.md) separates the declared dependency from source and runtime observations.

Verify both releases and recompute the TS-M11 comparison offline from the repository root. The verification uses the frozen artifacts and requires no Docker daemon or subject checkout.

```powershell
.\.venv\Scripts\python.exe tools/freeze_jss_phase4_v2.py
Get-Content results/jss/phase4-v2/report.md -Encoding utf8
```

### Source acquisition and evidence ablation

The [versioned roster](../results/jss/phase3-v1/corpus.csv) links 32 specifications to patches and pinned subjects. The [offline ablation report](../results/jss/phase3-v1/ablations.md) scores the 16 historical pairs. The [16 new designs](../mutations/jss/phase3-v1/implementation-manifest.yaml) have separate reference graphs and contracts. Their [review records](../cases/jss/phase3-v1/ground-truth-review.yaml) identify the intended claim, source locations, proposed validation and remaining uncertainty. The design review preceded execution. The [acquisition report](../results/jss/phase4-v1/report.md) records the corresponding runs.

Run the offline analysis with the project installed. It reads the frozen baseline and mutant inputs and [expanded source snapshots](../evidence/jss/phase3-v1/). It needs no subject checkout, scanner or runtime.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase3.py
Get-Content results/jss/phase3-v1/ablations.md -Encoding utf8
```

With all three clean pinned checkouts under `subjects/`, add `--verify-checkouts` to check the commits, source anchors and applicability of all 32 patches. These checks cannot establish a successful build, workload or intervention. For optional offline source reacquisition, run `python tools/acquire_jss_phase3.py` with Git, Docker Compose config and Semgrep 1.178.0 on PATH. It uses temporary local clones, applies only historical patches there and compares existing snapshots byte for byte. It starts no containers. Changes to [locked specifications](../cases/jss/phase3-v1/specifications.lock.json) require a separate version.

#### What the source comparison measures

The [original profile](../cases/real-evidence.yaml) has no TeaStore source roots. The [expanded profile](../cases/jss/phase3-v1/expanded-v1.yaml) adds Java scanning and broadens the Astronomy Shop and eShop source roots. Only source observations change between profiles. A source target can depend on a configuration binding during resolution. Selecting source evidence alone filters the resulting support records and does not imply that resolution was independent of configuration.

The [paired results](../results/jss/phase3-v1/ablations.csv) retain all seven nonempty evidence combinations for each profile. Missing inputs exclude the affected view from scoring. On the 11 common pairs, both profiles matched 9 with all three inputs. On the 16 pairs with expanded source evidence, Deployment plus Runtime and the three-input view both matched 13. Six matches had a confirmed new declaration within the compared descriptors. The [contract comparison](../results/jss/phase3-v1/comparison.csv) uses available mutant contract instances as its denominator and preserves unknown verdicts.

The expanded profile still misses all three gated M04 changes. The [.NET rule](../rules/semgrep/packs/dotnet-http.yaml) looks for typed HTTP client registrations. [AS-M04](../mutations/patches/astronomy-shop/AS-M04.patch) creates a gRPC channel and [ES-M04](../mutations/patches/eshop/ES-M04.patch) initializes a client directly. [TS-M04](../mutations/patches/teastore/TS-M04.patch) passes a named constant to the URL constructor, outside the [Java rule's](../rules/semgrep/packs/java-http.yaml) literal URL pattern. A separate [AS-M02 finding](../evidence/jss/phase3-v1/astronomy-shop/AS-M02/acquisition.json) has an unresolved target expression. It supplies no source edge. Its deployment declaration remains visible.

### Historical contract comparison

The [offline comparison](../results/jss/phase2-v1/comparison.md) evaluates Naive Union and evidence-completeness-aware conformance (ECAC) on the same 16 frozen pairs. The [decision rules and metrics](research/evidence-completeness.md) explain when missing evidence leaves a claim unknown and which historical labels can be scored.

Run the comparison from the repository root with the existing Python environment.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase2.py
Get-Content results/jss/phase2-v1/comparison.md -Encoding utf8
```

### Baseline and mutant separation

From the repository root, use Python 3.12+ with the project installed. These PowerShell commands read the [explicit evidence roles](../cases/jss/phase1-v1.yaml), [recovered baseline snapshots](../evidence/jss/phase1-v1/) and frozen captures. They run no subjects and require no upstream checkout.

```powershell
.\.venv\Scripts\python.exe tools/run_jss_phase1.py
Get-Content results/jss/phase1-v1/empirical-validity-report.md -Encoding utf8
```

The [inventory](../results/jss/phase1-v1/evidence-inventory.json) records SHA-256 checks, missing inputs, shared traces and execution limitations. The [paired JSON](../results/jss/phase1-v1/paired-mutation-results.json), [summary](../results/jss/phase1-v1/paired-mutation-summary.csv) and [baseline violations](../results/jss/phase1-v1/baseline-violations.csv) distinguish reference discrepancies, observed changes and oracle matches. The [manual review](../cases/jss/reference-review.yaml) only annotates discrepancies.

Optional offline reacquisition requires the three clean locked checkouts under `subjects/`, Docker Compose config and Semgrep 1.178.0 on PATH. It uses the original [profiles](../cases/real-evidence.yaml) and compares existing snapshots byte for byte without replacing them. It does not start containers or workloads.

```powershell
.\.venv\Scripts\Activate.ps1
python tools/acquire_subjects.py verify
python tools/acquire_jss_baselines.py
```

## Historical suite and fixtures

The standard CLI scores evidence against the reference. Its default [fixture suite](../cases/suite.yaml) exercises the evaluator on synthetic data. Pass an explicit [historical master suite](../cases/real/master-suite.yaml) for the 16 original cases. Use the [paired evaluation](#paired-structural-evaluation) for the full corpus.

```sh
archdrift run-suite --suite cases/real/master-suite.yaml --output results/experiment-suite
```

### Run one historical system

| System | Mutations | Suite definition |
|---|---:|---|
| Astronomy Shop | 6 | [astronomy-suite.yaml](../cases/real/astronomy-suite.yaml) |
| eShop | 5 | [eshop-suite.yaml](../cases/real/eshop-suite.yaml) |
| TeaStore | 5 | [teastore-suite.yaml](../cases/real/teastore-suite.yaml) |

For example, evaluate eShop into its own output directory.

```sh
archdrift run-suite --suite cases/real/eshop-suite.yaml --output results/experiment-suite/eshop
```

### Replay the historical reports

The [master suite runner](../tools/run_real_master_suite.py) verifies input hashes and the historical fingerprint, then renders the archived views into `results/experiment-suite/legacy/`. The original [master reports](../results/real-experiments/master) remain untouched. The optional `--paper` flag writes a discussion of pooled evidence in the original cohort.

```sh
python tools/run_real_master_suite.py
python tools/run_real_master_suite.py --paper
```

| Output | Contents |
|---|---|
| [suite-report.md](../results/real-experiments/master/suite-report.md) | Overall, per-system, and per-mutation results |
| [suite-summary.csv](../results/real-experiments/master/suite-summary.csv) | One row per mutation and evidence view |
| [suite-result.json](../results/real-experiments/master/suite-result.json) | Detailed graphs, evidence support, evaluations, and metrics |
| [suite-manifest.json](../results/real-experiments/master/suite-manifest.json) | Case inventory, input SHA-256 digests, suite and implementation fingerprints |
| [Pooled evidence in the original cohort](../results/real-experiments/master/pooled-results-discussion.md) | Results tables, evidence complementarity, blind spots, and study limitations |

## Optional acquisition tooling

The [subject lock](../cases/subjects.lock.yaml) pins the upstream repositories. The [patches](../mutations/patches) implement the mutations, and the [implementation manifest](../mutations/implementation-manifest.yaml) links them to their oracles. The [frozen evidence](../evidence/real/experiments) contains normalized Non-Runtime observations, baseline and mutant OTLP traces, and execution records. The master manifest records the bytes used by the evaluator. Git checkout rules preserve the line endings needed to reproduce those hashes. [Master manifest](../results/real-experiments/master/suite-manifest.json) · [Git attributes](../.gitattributes)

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

The system runners accept fresh executions only for the extension cohort. They validate the workload and capture before writing separate detector diagnostics. A missed relation is retained, including when a removal cannot be inferred from a finite trace. Use each runner's `--help` output for additional local tooling and inputs. Fresh captures, builds, and worktrees are local outputs under paths such as `results/runtime/`, `subjects/`, and `workspaces/`. [Astronomy Shop runner](../tools/run_astronomy_runtime.py) · [eShop runner](../tools/run_eshop_runtime_smoke.py) · [TeaStore runner](../tools/run_teastore_runtime.py) · [Evidence profiles](../cases/jss/phase3-v1/expanded-v1.yaml)
