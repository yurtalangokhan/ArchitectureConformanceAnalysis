# ArchitectureDrift Experiment Report

Suite: `architecture-drift-eshop-real-es-m04`

Suite fingerprint: `5dc97e5e610d93b7256ed7c241eb17439e75b0e2ad9c016e26541b12f8671e21`

Implementation fingerprint: `6603539adafc3bb178435c6775afc3334f1d8773840769de2710200a4ade3a88`

Git commit: `7c3699799085af305c8b36caa78531b7cd52a20a`

## Aggregated Results

| Scope | Cases | Evidence | Fully detected | Detection rate | Structural P | Structural R | Structural F1 | Contract P | Contract R | Contract F1 | Evaluability |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| eshop | 1 | NON_RUNTIME | 0 | 0.000 | N/A | 0.000 | N/A | N/A | 0.000 | N/A | 1.000 |
| eshop | 1 | RUNTIME | 0 | 0.000 | 0.000 | 0.000 | 0.000 | N/A | 0.000 | N/A | 0.800 |
| eshop | 1 | FUSED | 0 | 0.000 | 0.000 | 0.000 | 0.000 | N/A | 0.000 | N/A | 1.000 |
| overall | 1 | NON_RUNTIME | 0 | 0.000 | N/A | 0.000 | N/A | N/A | 0.000 | N/A | 1.000 |
| overall | 1 | RUNTIME | 0 | 0.000 | 0.000 | 0.000 | 0.000 | N/A | 0.000 | N/A | 0.800 |
| overall | 1 | FUSED | 0 | 0.000 | 0.000 | 0.000 | 0.000 | N/A | 0.000 | N/A | 1.000 |

## Per-Mutation Detection

| System | Mutation | Non-Runtime | Runtime | Fused |
|---|---|---:|---:|---:|
| eshop | ES-M04 | No | No | No |

## Reproducibility

The suite manifest explicitly defines the case set. Each case includes SHA-256 digests of its baseline, contracts, mutation oracle, and evidence artifacts. The implementation fingerprint covers the ArchitectureDrift Python sources and pyproject.toml.
