# ArchitectureConformanceStudy

This monorepo contains two independently installable Python projects for
studying architecture conformance in microservices. A single Git checkout
includes both codebases, the original experiment archive and the frozen
independent comparison.

| Project | Purpose | Results |
|---|---|---|
| [ECAC](ECAC/README.md) | Evidence-Completeness-Aware Architecture Conformance using source, deployment and runtime evidence | [Study report](ECAC/results/report.md) · [Data index](ECAC/results/README.md) |
| [IndependentDescriptorChecker](IndependentDescriptorChecker/README.md) | Check bounded declaration queries directly in Compose and Aspire files | [Independent results](IndependentDescriptorChecker/results/study-v1/independent-summary.json) · [Comparison](IndependentDescriptorChecker/results/study-v1/comparison/comparison-summary.md) |

The [bounded comparison](IndependentDescriptorChecker/docs/experimental-protocol.md)
matched 76 role-specific assessments covering 39 distinct queries. The
independent checker and certificate-enabled ECAC agreed on all 39 queries.
This comparison concerns declarations only. The [structural study](ECAC/results/study/evaluation-v1/report.md)
has a different scope and denominator.

## Set up both projects

Use a Git checkout to retain the required file encodings and line endings.
Start in the directory containing this README. Each project owns its
`pyproject.toml`, `src`, `tests`, `tools`, virtual environment and results.
The two packages have no dependency on each other.

```powershell
$python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
& $python -m venv .\ECAC\.venv
& $python -m venv .\IndependentDescriptorChecker\.venv
& .\ECAC\.venv\Scripts\python.exe -m pip install -e '.\ECAC[dev]' 'ruff==0.16.8'
& .\IndependentDescriptorChecker\.venv\Scripts\python.exe -m pip install -e '.\IndependentDescriptorChecker[test]'
```

Adjust the interpreter path if Python 3.12 or newer is installed elsewhere.
On Linux or macOS use `python3.12` and the corresponding `.venv/bin/python`.
ECAC uses the pre-migration Ruff version to keep the archived
implementation unchanged. IEDC pins its own tool versions.

## Verify the checkout

Run the tests, Ruff and mypy from each project directory with its own
interpreter. The PowerShell entry point also checks package isolation and
the hashes of the frozen independent run. The optional Java rule test
runs when the Semgrep CLI is on `PATH`.

```powershell
.\verify.ps1
```

To additionally reproduce the descriptor experiment offline, make the three
[pinned subject repositories](ECAC/cases/subjects.lock.yaml)
available under `ECAC/subjects/` or pass their parent directory.
The subject checkouts are local inputs and are ignored by Git.

```powershell
.\verify.ps1 -Replay
```

For checkouts stored elsewhere, use `.\verify.ps1 -Replay -Subjects 'E:\Study\subjects'`.

The replay authenticates the original descriptors, checks them independently,
then runs the post-hoc comparison. It writes to an ignored output directory
and compares the decisions and tables with the frozen experiment. No
microservice applications or containers are started.

## Paths and provenance

Use `ArchitectureConformanceStudy` as the checkout name. The commands
work from any checkout name. The original ArchitectureDrift project now
lives in `ECAC/`. Its Python package and command retain the name `archdrift`
so archived scripts and experiment fingerprints remain valid.

Start the [ECAC instructions](ECAC/docs/reproduction.md)
inside `ECAC/`. The [IEDC instructions](IndependentDescriptorChecker/README.md#windows-powershell-reproduction)
start at this monorepo root. Manifest paths remain relative to their
original project or archive. Archived references to the repository root
mean the corresponding project directory.

The monorepo retains the original ArchitectureDrift revision `c563b20`
and the independent checker, result freeze and comparison commits
`12129ca`, `f4fd23e` and `e2f6ae3`. The [independence statement](IndependentDescriptorChecker/docs/independence.md)
describes the boundary between checking and comparison. Do not overwrite
historical results or rerun the historical runtime experiments.
