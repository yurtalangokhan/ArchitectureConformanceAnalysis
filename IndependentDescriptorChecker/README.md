# Independent Exhaustive Descriptor Checker

[Monorepo overview](../README.md) · [ECAC archive](../ECAC/README.md)

IEDC checks explicit, bounded microservice declarations directly in Compose
and .NET Aspire artifacts. Preparation and checking run without the
ECAC Python package or prior verdicts. The separate comparison
uses the archived completeness-v1 release only after verification.

## Study v1

All 76 eligible assessments from 17 pairs were matched. They collapse to
39 semantic queries. All inputs were supported. Counts below give
satisfied, violated and unknown decisions in that order.

| Method | Role assessments | Distinct queries | Exact agreement with IEDC |
|---|---|---|---|
| IEDC | 69 / 7 / 0 | 32 / 7 / 0 | — |
| ECAC without certificates | 29 / 4 / 43 | 13 / 4 / 22 | 33/76 and 17/39 |
| ECAC with certificates | 69 / 7 / 0 | 32 / 7 / 0 | 76/76 and 39/39 |

All 43 differences involved an abstention by ECAC without certificates.
IEDC satisfied 40 of these assessments and violated three. The latter were
the mutant checks AS-M07/AS-C007, ES-M06/ES-C006 and TS-M06/TS-C006.
Both methods agreed whenever both gave definitive verdicts. Agreement
does not estimate accuracy or demonstrate runtime behavior.

* [All groups and comparisons](results/study-v1/comparison/comparison-summary.md)
* [All differences](results/study-v1/comparison/disagreements.csv) and [all matrix cells](results/study-v1/comparison/agreement-matrix.csv)
* [Per-assessment inspections](results/study-v1/independent-verdicts.jsonl) and [selection exclusions](results/study-v1/exclusions.csv)
* [Artifact discovery](docs/artifact-discovery.md), [protocol](docs/experimental-protocol.md) and [independence](docs/independence.md)

## Windows PowerShell reproduction

Use Git, the original local archive, and local subject Git objects at the
[three pinned revisions](docs/artifact-discovery.md). Python 3.12.10 was
used here. Adjust the interpreter location for another installation.
Dependency installation can require a package index. All subsequent
steps use local files. Stop on a nonzero exit code and inspect the error.
The already provisioned environment can skip creation and installation.
Start in the monorepo root. Keep the checker in its own environment.

```powershell
Set-Location .\IndependentDescriptorChecker
$archive = (Resolve-Path -LiteralPath '..\ECAC').Path
$subjects = Join-Path $archive 'subjects'
$ecac = Join-Path $archive 'results\study\completeness-v1\intent-aware-decisions.csv'
$manifest = 'experiments\query-manifest.json'
$out = 'results\local-replay-ecac'

$python312 = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    & $python312 -m venv .venv
}
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m pip install -e ".[test]"
python -m pip check

iedc prepare --archive $archive --manifest $manifest
iedc validate --archive $archive --subjects $subjects --manifest $manifest
python tools\verify_pins.py --archive $archive --subjects $subjects --manifest $manifest
python -m pytest
python -m ruff check
python -m mypy src tests tools

iedc verify --manifest $manifest --out results\study-v1
iedc run --archive $archive --subjects $subjects --manifest $manifest --out $out
iedc verify --manifest $manifest --out $out
iedc compare --archive $archive --ecac $ecac --manifest $manifest --out $out

Get-Content "$out\independent-summary.json"
Get-Content "$out\comparison\comparison-summary.md"
Import-Csv "$out\comparison\disagreements.csv" |
    Format-Table assessment_id, without, with, iedc
Import-Csv "$out\comparison\unmatched-assessments.csv"
```

Preparation uses experiments/profiles by default. Override with
`--profiles`. The subjects root contains one repository per subject.
The pin audit uses all three Git object stores. The checker itself needs
only the frozen manifest and hash, the archived primary and overlay
files, and the locked Astronomy Shop .env Git blob. It ignores workstation
overrides. No build, container, live service or trace is involved.

The result directory is immutable. Repeating the commands with identical
bytes is safe. Use a fresh `$out` for a different checkout, Python version
or other provenance change. Use a new manifest path for different inputs.
Never replace study-v1. The execution record identifies the last Git commit
touching independent source files and their raw hashes. The comparison
module is recorded separately. Missing Git history can change this metadata.

The checker now defaults to the sibling `../ECAC` archive. Use `--archive`
to select a different location. The directory rename changed the CLI
default and the replay output path. The inspection rules are unchanged.
The original study-v1 execution records the standalone commit. A replay
here records the latest checker commit, which also changes the execution manifest
hash and comparison provenance. The commands above write to a separate
ignored directory. Compare the deterministic decisions with the original.

```powershell
(Get-FileHash "$out\independent-verdicts.jsonl").Hash -eq (Get-FileHash 'results\study-v1\independent-verdicts.jsonl').Hash
```

## Supported fragment

Compose accepts environment mappings and string lists. It checks named
service address imports and TeaStore registry host bindings, direct
host endpoints and simple pinned variable substitution. Competing
overrides, ambiguous names and unsupported selected syntax leave open
questions. Aspire uses C# syntax trees for top-level AddProject
initializers and direct WithReference calls with unique project variables.
WithEnvironment, callbacks, infrastructure resources and helper behavior
supply no direct project reference. See the protocol for exact boundaries.

The checker returns a verdict for every supplied assessment. An unreadable
artifact or a hash failure yields UNKNOWN with INPUT_FAILURE status.
Unexpected execution exceptions stop the command. IEDC does not implement
general Compose interpolation, a C# compiler, deployment recovery or a
runtime conformance oracle.
