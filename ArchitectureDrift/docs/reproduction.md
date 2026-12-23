# Reproducing ArchitectureDrift

[Installation](../README.md#installation) · [Study report](../results/report.md) · [Results by system](../results/README.md) · [Evidence inventory](../evidence/README.md)

From the [monorepo root](../../README.md), run `cd ArchitectureDrift` before
following this guide. Archived commands and manifest paths resolve from
this directory. The [independent checker](../../IndependentDescriptorChecker/README.md)
has its own installation and replay instructions.

## Checkout and input integrity

Use a Git checkout on Linux, macOS and Windows. The [attributes](../.gitattributes) specify the byte representation required by the capture records. In particular, `runtime/astronomy/otelcol-capture.yml` uses CRLF in the working tree even with `core.autocrlf=false`. The acquisition record checks the SHA-256 of those exact bytes. Source archives and automatic editor conversions can change them.

```sh
git ls-files --eol -- runtime/astronomy/otelcol-capture.yml
```

Expect `i/lf`, `w/crlf` and `text eol=crlf`. An existing working tree may retain its old line endings after an attributes update. A fresh clone applies the rule automatically. Preserve local edits and the archived hashes when diagnosing a mismatch.

## Recorded identifiers and public paths

The [data index](../results/README.md) groups the study by analysis. Versioned directories under `cases/study`, `evidence/study`, `mutations/study` and `results/study` use the same names. The following commands run from the ArchitectureDrift project directory with the installed environment active.

| Analysis | Directory | Offline entry point |
|---|---|---|
| Baseline audit | `baseline-v1` | `python tools/run_baseline_audit.py` |
| Contract comparison | `contracts-v1` | `python tools/run_contract_comparison.py` |
| Source ablation | `ablation-v1` | `python tools/run_ablations.py` |
| Acquisition and supplement | `acquisition-v1`, `acquisition-v2` | `python tools/freeze_supplement.py` |
| Paired evaluation | `evaluation-v1` | `python tools/run_evaluation.py --verify` |
| Scoped declarations | `completeness-v1` | `python tools/run_completeness.py --verify` |
| Supplementary analysis | `supplementary-v1` | `python tools/supplementary_analysis.py --verify` |
| Reviewed release | `supplementary-reviewed-v1` | `python tools/reviewed_study.py --verify` |

Use a disposable checkout for the first three commands, which regenerate the historical reports. The remaining commands check the distributed files in place.

Moving a file does not change the identity of a recorded observation. The original protocol, specification locks, acquisition metadata and runtime evidence IDs contain historical names. The [path mapping](../src/archdrift/experiments/recorded_paths.py) translates those exact prefixes. To locate a recorded witness, use `published_path(record["artifact"])` from `archdrift.experiments.recorded_paths` with the ArchitectureDrift project directory. This preserves the graph and decision fingerprints used by the archived performance trials.

The supplement pins the [original acquisition manifest](../results/study/acquisition-v1/recorded-hashes.json). The [distribution manifest](../results/study/acquisition-v1/hashes.json) checks the files under their public paths. For records with masked account names, the [metadata ledger](../evidence/study/public-metadata.json) distinguishes original and public digests. Replaying the results uses the public copies and requires no private files. The [evidence map](../evidence/README.md) describes the remaining benchmark configuration and environment metadata.

## Scoped completeness and validity

The [declaration study](../results/study/completeness-v1/report.md) uses the existing frozen pairs and [verified declarations](../evidence/study/completeness-v1/README.md). After installation, run from the ArchitectureDrift project directory.

```powershell
python tools/run_completeness.py --verify
python tools/run_completeness.py --output workspaces/completeness-reproduction
python tools/index_results.py --check
```

The first command validates the earlier release, the pinned inputs and the entire new package by independent offline replay. The second requires a new output directory. With no arguments the runner verifies an existing release or builds a missing one. The seven structural evidence views use the same paired observations as the primary evaluation. The bounded declaration results use their own denominators.

Optional `python tools/completeness_pins.py` also checks recovery against the three existing local Git object stores. It runs no builds. The [release metadata](../results/study/completeness-v1/zenodo-metadata.json) is a draft for that archive.

## Supplementary analysis

The [historical review notice](../results/study/completeness-v1/ground-truth-review-status.md) and the integrated report predate the [initial design ratings](../results/study/expert-validation-v1/README.md). Those ratings matched on 30/33 designs (unweighted κ = 0.765). The [reviewed supplement](#reviewed-supplement) records consensus on all seven joint revision requests and three splits. Technical revisions remain outstanding. For the closed campaign, skip packet preparation and use the reviewed supplement instructions.

Use the [existing installation](../README.md#installation) and run the historical checks first. The [supplement](../results/study/supplementary-v1/README.md) reads only archived inputs and adds no dependencies. Run from the ArchitectureDrift project directory with the environment active. Use fresh directories for generation. Verification regenerates outputs temporarily and compares every file.

```powershell
python tools/index_results.py --check
python tools/run_evaluation.py --verify
python tools/run_completeness.py --verify
python tools/supplementary_analysis.py --verify
python tools/supplementary_analysis.py --output workspaces/supplementary-replay
python tools/supplementary_analysis.py --verify --output workspaces/supplementary-replay
python tools/supplementary_analysis.py --review-packet workspaces/supplementary-packet-copy
```

Keep the review workspace private. Give each declaration reviewer a separate fresh copy of `blind/`. Keep `private-mapping.csv` with the coordinator. Reviewers complete `blind/assessments.csv` for 18 distinct queries, following the enclosed instructions. Record actual author assessments as `AUTHOR_REVIEW`. Use `INDEPENDENT_HUMAN_REVIEW` only after verifying independence and documenting prior exposure privately. A decision of `UNRESOLVED` supplies no label.

### Compare independent declaration reviews

Preserve the two returns before any discussion. Use the architect as A and the senior software engineer as B. Set the paths to the actual filenames. The comparison reads UTF-8 CSV and also handles a single Excel worksheet with one complete CSV record per shared-string cell in column A, even under a `.csv` extension. It leaves both files intact. All outputs stay private and existing outputs are protected against overwrites.

```powershell
$review = 'workspaces/supplementary-packet-copy'
$a = "$review/assessments-reviewer-a.csv"
$b = "$review/assessments-reviewer-b.csv"
$pair = @('--template', "$review/blind/assessments.csv", '--compare', $a, $b)
python tools/declaration_agreement.py @pair --output $review
```

The tool checks both independent submissions against the blank prompts by `validation_id`. Each query contributes once, even when multiple assessment rows share it. Read `agreement.md` and `agreement.json` for pre-reconciliation raw agreement, marginal counts, unweighted Cohen’s κ and input digests. In `confusion-matrix.csv`, rows represent A and columns represent B. All three categories count toward agreement. The unresolved count covers unique queries where either reviewer answered `UNRESOLVED`. Joint abstentions remain unresolved. When expected agreement is one, κ is undefined (`null`). Interpret the small sample alongside the decision distributions. Use the procedure below for the completed round with Excel-quoted exports.

Matching decisions retain both rationales. If decisions differ, the tool lists the pairs in `disagreements.csv` and withholds `declarations-completed.csv`. In that case, copy `reconciliation-template.csv` to `resolutions.csv` and record the actual `decision`, `rationale` and `source` for every split. Keep the paired reviews intact. Run the following command only after reconciliation, using the same inputs and a fresh output directory.

```powershell
python tools/declaration_agreement.py @pair --resolutions "$review/resolutions.csv" --output "$review/resolved"
```

Use the resulting `declarations-completed.csv` with `--assessments` below, adjusting the path to include `resolved/` if needed. A single reviewer can still supply the original completed CSV directly. The standalone comparison leaves the archived supplement and its verified code unchanged.

## Reviewed supplement

The [reviewed archive](../results/study/supplementary-reviewed-v1/README.md) records the completed review round. The [empirical summary](final-empirical-summary.md) traces each analysis to its source. All ten consensus outcomes request revisions. The [technical changes](expert-review-limitations.md) remain future work. The original 33 pairs and target labels remain primary. Scenario E applies hypothetical substitutions only to named targets. The accepted-design analysis filters complete mutation pairs by the two initial votes.

For public verification, run the four historical checks above and then the following command. It checks the published manifest and input digests, replays the original supplement, and recomputes the structural tables from frozen decisions, public votes and the consensus outcomes. The released matrix supports the aggregate declaration comparison. Public verification cannot authenticate private submissions or recover free text.

```powershell
python tools/reviewed_study.py --verify
```

### Protected reproduction

The coordinator retains both returns, the blank packet, private mapping, original agreement files, completed declarations and the meeting record. Running the following commands requires those protected inputs. Use fresh output locations for creation. For an existing replay, skip creation and verify it in place. Keep the private intermediate reports separate from the release. Their templates describe the earlier review workflow.

```powershell
$review = 'workspaces/supplementary-review'
$normalized = 'workspaces/review-inputs-v1'
$replay = 'workspaces/supplementary-reviewed-v1'
python tools/review_inputs.py --review $review --output $normalized
$records = @('--adjudication', "$normalized/adjudication-normalized.csv", '--assessments', "$normalized/declarations-completed.csv")
python tools/supplementary_analysis.py --output $replay @records
python tools/supplementary_analysis.py --verify --output $replay @records
python tools/reviewed_study.py --review $review --replay $replay --output workspaces/reviewed-copy
python tools/reviewed_study.py --review $review --replay $replay --verify
```

The normalizer accepts the dot or hyphen reviewer filenames and prefers `adjudication-completed.csv` with `adjudication-normalized.csv` as a fallback. It decodes UTF-8 with an optional BOM and removes a single Excel quoting layer only when the record recovers the header width. It checks every design field and decision against the prepared tasks and meeting record. It verifies the blind prompts, descriptors and mapping and repeats the pre-reconciliation comparison. Earlier workbook digests differ from the current CSV exports. The combined decisions and rationales and the matrix reproduce byte for byte. The protected check repeats normalization in isolation and verifies the complete replay before comparing all released files. Never distribute the intermediate files.

## Paired structural evaluation

From the ArchitectureDrift project directory, use an installed Python 3.12+ environment. The commands below work in PowerShell and Bash with the virtual environment active.

```sh
python tools/index_results.py --check
python tools/run_evaluation.py --verify
```

The first check rebuilds the combined tables in memory. The second verifies the design, code and input hashes, reconstructs the role-specific graphs, replays decisions and trace masks, and checks the generated reports against the [manifest](../results/study/evaluation-v1/manifest.json). It verifies archived timing records by hash. No subject checkout, Docker daemon or network connection is needed for this replay.

To collect new offline timings, choose a directory that does not yet exist.

```sh
python tools/run_evaluation.py --output workspaces/evaluation-reproduction
```

Compare the substantive digest with the published release. Timing, peak memory and machine metadata can differ across invocations. The [environment record](../results/study/evaluation-v1/environment.json) documents the measured versions. The [protocol](../cases/study/evaluation-v1/method.md) describes scoring, shared baselines, repeated runs, uncertainty and limitations.

## Earlier releases

The optional commands below reproduce the individual analyses. The baseline audit, historical contract comparison and source ablation scripts write to their original report directories. Use a disposable checkout for those scripts. Acquisition verification and the two offline verification commands leave archived files in place.

### Acquisition and corpus verification

The [expanded suite](../cases/study/acquisition-v2/master-suite.yaml) has **33 unique mutations**, 11 each for OpenTelemetry Astronomy Shop, .NET eShop and TeaStore. The [inventory](../results/study/acquisition-v2/inventory.csv) preserves all 32 cases from the [first release](../results/study/acquisition-v1/report.md) and adds [TS-M11](../cases/study/acquisition-v2/teastore/TS-M11.yaml). Baselines, repetitions, retries and controls are separate from this count.

Like AS-M11 and ES-M11, TS-M11 introduces a service endpoint through deployment configuration. The [protocol](../cases/study/acquisition-v2/protocol.yaml) specifies one fresh unpatched TeaStore execution and one mutant execution under the standard workload. The [report](../results/study/acquisition-v2/report.md) separates the declared dependency from source and runtime observations.

Verify both releases and recompute the TS-M11 comparison offline from the ArchitectureDrift project directory. The verification uses the frozen artifacts and requires no Docker daemon or subject checkout.

```powershell
.\.venv\Scripts\python.exe tools/freeze_supplement.py
Get-Content results/study/acquisition-v2/report.md -Encoding utf8
```

### Source acquisition and evidence ablation

The [versioned roster](../results/study/ablation-v1/corpus.csv) links 32 specifications to patches and pinned subjects. The [offline ablation report](../results/study/ablation-v1/ablations.md) scores the 16 historical pairs. The [16 new designs](../mutations/study/ablation-v1/implementation-manifest.yaml) have separate reference graphs and contracts. Their [review records](../cases/study/ablation-v1/ground-truth-review.yaml) identify the intended claim, source locations, proposed validation and remaining uncertainty. The design review preceded execution. The [acquisition report](../results/study/acquisition-v1/report.md) records the corresponding runs.

Run the offline analysis with the project installed. It reads the frozen baseline and mutant inputs and [expanded source snapshots](../evidence/study/ablation-v1/). It needs no subject checkout, scanner or runtime.

```powershell
.\.venv\Scripts\python.exe tools/run_ablations.py
Get-Content results/study/ablation-v1/ablations.md -Encoding utf8
```

With all three clean pinned checkouts under `subjects/`, add `--verify-checkouts` to check the commits, source anchors and applicability of all 32 patches. These checks cannot establish a successful build, workload or intervention. For optional offline source reacquisition, run `python tools/acquire_source_snapshots.py` with Git, Docker Compose config and Semgrep 1.178.0 on PATH. It uses temporary local clones, applies only historical patches there and compares existing snapshots byte for byte. It starts no containers. Changes to [locked specifications](../cases/study/ablation-v1/specifications.lock.json) require a separate version.

#### What the source comparison measures

The [original profile](../cases/real-evidence.yaml) has no TeaStore source roots. The [expanded profile](../cases/study/ablation-v1/expanded-v1.yaml) adds Java scanning and broadens the Astronomy Shop and eShop source roots. Only source observations change between profiles. A source target can depend on a configuration binding during resolution. Selecting source evidence alone filters the resulting support records and does not imply that resolution was independent of configuration.

The [paired results](../results/study/ablation-v1/ablations.csv) retain all seven nonempty evidence combinations for each profile. Missing inputs exclude the affected view from scoring. On the 11 common pairs, both profiles matched 9 with all three inputs. On the 16 pairs with expanded source evidence, Deployment plus Runtime and the three-input view both matched 13. Six matches had a confirmed new declaration within the compared descriptors. The [contract comparison](../results/study/ablation-v1/comparison.csv) uses available mutant contract instances as its denominator and preserves unknown verdicts.

The expanded profile still misses all three gated M04 changes. The [.NET rule](../rules/semgrep/packs/dotnet-http.yaml) looks for typed HTTP client registrations. [AS-M04](../mutations/patches/astronomy-shop/AS-M04.patch) creates a gRPC channel and [ES-M04](../mutations/patches/eshop/ES-M04.patch) initializes a client directly. [TS-M04](../mutations/patches/teastore/TS-M04.patch) passes a named constant to the URL constructor, outside the [Java rule's](../rules/semgrep/packs/java-http.yaml) literal URL pattern. A separate [AS-M02 finding](../evidence/study/ablation-v1/astronomy-shop/AS-M02/acquisition.json) has an unresolved target expression. It supplies no source edge. Its deployment declaration remains visible.

### Historical contract comparison

The [offline comparison](../results/study/contracts-v1/comparison.md) evaluates Naive Union and evidence-completeness-aware conformance (ECAC) on the same 16 frozen pairs. The [decision rules and metrics](research/evidence-completeness.md) explain when missing evidence leaves a claim unknown and which historical labels can be scored.

Run the comparison from the ArchitectureDrift project directory with the existing Python environment.

```powershell
.\.venv\Scripts\python.exe tools/run_contract_comparison.py
Get-Content results/study/contracts-v1/comparison.md -Encoding utf8
```

### Baseline and mutant separation

From the ArchitectureDrift project directory, use Python 3.12+ with the project installed. These PowerShell commands read the [explicit evidence roles](../cases/study/baseline-v1.yaml), [recovered baseline snapshots](../evidence/study/baseline-v1/) and frozen captures. They run no subjects and require no upstream checkout.

```powershell
.\.venv\Scripts\python.exe tools/run_baseline_audit.py
Get-Content results/study/baseline-v1/empirical-validity-report.md -Encoding utf8
```

The [inventory](../results/study/baseline-v1/evidence-inventory.json) records SHA-256 checks, missing inputs, shared traces and execution limitations. The [paired JSON](../results/study/baseline-v1/paired-mutation-results.json), [summary](../results/study/baseline-v1/paired-mutation-summary.csv) and [baseline violations](../results/study/baseline-v1/baseline-violations.csv) distinguish reference discrepancies, observed changes and oracle matches. The [manual review](../cases/study/reference-review.yaml) only annotates discrepancies.

Optional offline reacquisition requires the three clean locked checkouts under `subjects/`, Docker Compose config and Semgrep 1.178.0 on PATH. It uses the original [profiles](../cases/real-evidence.yaml) and compares existing snapshots byte for byte without replacing them. It does not start containers or workloads.

```powershell
.\.venv\Scripts\Activate.ps1
python tools/acquire_subjects.py verify
python tools/acquire_baselines.py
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

The original preparation scripts included fixed expectations for some detections and could stop on a mismatch. This limits what can be inferred about the selection of the historical cohort. The archived [16 cases](../cases/real/master-suite.yaml) include the missed detections. Current offline replay uses the recorded inputs and retains all outcomes. A comparison with archived results checks reproducibility after evaluation.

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

The system runners accept fresh executions only for the extension cohort. They validate the workload and capture before writing separate detector diagnostics. A missed relation is retained, including when a removal cannot be inferred from a finite trace. Use each runner's `--help` output for additional local tooling and inputs. Fresh captures, builds, and worktrees are local outputs under paths such as `results/runtime/`, `subjects/`, and `workspaces/`. [Astronomy Shop runner](../tools/run_astronomy_runtime.py) · [eShop runner](../tools/run_eshop_runtime_smoke.py) · [TeaStore runner](../tools/run_teastore_runtime.py) · [Evidence profiles](../cases/study/ablation-v1/expanded-v1.yaml)
