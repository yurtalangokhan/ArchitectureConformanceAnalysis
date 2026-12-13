# ArchitectureDrift Experiment Report

Suite: `architecture-drift-eshop-real`

Suite fingerprint: `d394ef586b81a1e0829ae9528f57b8c0186239795a6d5e37732cdef9fedc9051`

Implementation fingerprint: `6603539adafc3bb178435c6775afc3334f1d8773840769de2710200a4ade3a88`

Git commit: `7c3699799085af305c8b36caa78531b7cd52a20a`

## Aggregated Results

| Scope | Cases | Evidence | Fully detected | Detection rate | Structural P | Structural R | Structural F1 | Contract P | Contract R | Contract F1 | Evaluability |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| eshop | 5 | NON_RUNTIME | 2 | 0.400 | 1.000 | 0.400 | 0.571 | 1.000 | 0.400 | 0.571 | 1.000 |
| eshop | 5 | RUNTIME | 3 | 0.600 | 0.188 | 0.600 | 0.286 | 1.000 | 0.600 | 0.750 | 0.720 |
| eshop | 5 | FUSED | 4 | 0.800 | 0.235 | 0.800 | 0.364 | 1.000 | 0.800 | 0.889 | 1.000 |
| overall | 5 | NON_RUNTIME | 2 | 0.400 | 1.000 | 0.400 | 0.571 | 1.000 | 0.400 | 0.571 | 1.000 |
| overall | 5 | RUNTIME | 3 | 0.600 | 0.188 | 0.600 | 0.286 | 1.000 | 0.600 | 0.750 | 0.720 |
| overall | 5 | FUSED | 4 | 0.800 | 0.235 | 0.800 | 0.364 | 1.000 | 0.800 | 0.889 | 1.000 |

## Per-Mutation Detection

| System | Mutation | Non-Runtime | Runtime | Fused |
|---|---|---:|---:|---:|
| eshop | ES-M01 | No | Yes | Yes |
| eshop | ES-M02 | Yes | No | Yes |
| eshop | ES-M03 | Yes | Yes | Yes |
| eshop | ES-M04 | No | No | No |
| eshop | ES-M05 | No | Yes | Yes |

## Reproducibility

The suite manifest explicitly defines the case set. Each case includes SHA-256 digests of its baseline, contracts, mutation oracle, and evidence artifacts. The implementation fingerprint covers the ArchitectureDrift Python sources and pyproject.toml.
