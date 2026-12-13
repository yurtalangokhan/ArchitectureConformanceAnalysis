# ArchitectureDrift Experiment Report

Suite: `architecture-drift-teastore-real`

Suite fingerprint: `a22ad6fb6be147299d569a2324a127d36b25e201a2d751913543fb91241a5fca`

Implementation fingerprint: `6603539adafc3bb178435c6775afc3334f1d8773840769de2710200a4ade3a88`

Git commit: `bee64e17c9e186fe972cf0d0b2619240f8473b3e`

## Aggregated Results

| Scope | Cases | Evidence | Fully detected | Detection rate | Structural P | Structural R | Structural F1 | Contract P | Contract R | Contract F1 | Evaluability |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| teastore | 5 | NON_RUNTIME | 2 | 0.400 | 0.167 | 0.400 | 0.235 | 1.000 | 0.400 | 0.571 | 1.000 |
| teastore | 5 | RUNTIME | 3 | 0.600 | 0.107 | 0.600 | 0.182 | 1.000 | 0.600 | 0.750 | 1.000 |
| teastore | 5 | FUSED | 4 | 0.800 | 0.103 | 0.800 | 0.182 | 1.000 | 0.800 | 0.889 | 1.000 |
| overall | 5 | NON_RUNTIME | 2 | 0.400 | 0.167 | 0.400 | 0.235 | 1.000 | 0.400 | 0.571 | 1.000 |
| overall | 5 | RUNTIME | 3 | 0.600 | 0.107 | 0.600 | 0.182 | 1.000 | 0.600 | 0.750 | 1.000 |
| overall | 5 | FUSED | 4 | 0.800 | 0.103 | 0.800 | 0.182 | 1.000 | 0.800 | 0.889 | 1.000 |

## Per-Mutation Detection

| System | Mutation | Non-Runtime | Runtime | Fused |
|---|---|---:|---:|---:|
| teastore | TS-M01 | No | Yes | Yes |
| teastore | TS-M02 | Yes | No | Yes |
| teastore | TS-M03 | Yes | Yes | Yes |
| teastore | TS-M04 | No | No | No |
| teastore | TS-M05 | No | Yes | Yes |

## Reproducibility

The suite manifest explicitly defines the case set. Each case includes SHA-256 digests of its baseline, contracts, mutation oracle, and evidence artifacts. The implementation fingerprint covers the ArchitectureDrift Python sources and pyproject.toml.
