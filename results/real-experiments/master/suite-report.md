# ArchitectureDrift Experiment Report

Suite: `architecture-drift-real-master`

Suite fingerprint: `d01b5b0df24359264a5031f6a8d93483f584c0890c6ede028b8964365a96bce2`

Implementation fingerprint: `6603539adafc3bb178435c6775afc3334f1d8773840769de2710200a4ade3a88`

Git commit: `bee64e17c9e186fe972cf0d0b2619240f8473b3e`

## Aggregated Results

| Scope | Cases | Evidence | Fully detected | Detection rate | Structural P | Structural R | Structural F1 | Contract P | Contract R | Contract F1 | Evaluability |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| astronomy-shop | 6 | NON_RUNTIME | 2 | 0.333 | 0.006 | 0.333 | 0.012 | 1.000 | 0.333 | 0.500 | 1.000 |
| astronomy-shop | 6 | RUNTIME | 4 | 0.667 | 0.167 | 0.667 | 0.267 | 0.667 | 0.667 | 0.667 | 0.611 |
| astronomy-shop | 6 | FUSED | 5 | 0.833 | 0.015 | 0.833 | 0.030 | 0.714 | 0.833 | 0.769 | 1.000 |
| eshop | 5 | NON_RUNTIME | 2 | 0.400 | 1.000 | 0.400 | 0.571 | 1.000 | 0.400 | 0.571 | 1.000 |
| eshop | 5 | RUNTIME | 3 | 0.600 | 0.188 | 0.600 | 0.286 | 1.000 | 0.600 | 0.750 | 0.720 |
| eshop | 5 | FUSED | 4 | 0.800 | 0.235 | 0.800 | 0.364 | 1.000 | 0.800 | 0.889 | 1.000 |
| teastore | 5 | NON_RUNTIME | 2 | 0.400 | 0.167 | 0.400 | 0.235 | 1.000 | 0.400 | 0.571 | 1.000 |
| teastore | 5 | RUNTIME | 3 | 0.600 | 0.107 | 0.600 | 0.182 | 1.000 | 0.600 | 0.750 | 1.000 |
| teastore | 5 | FUSED | 4 | 0.800 | 0.103 | 0.800 | 0.182 | 1.000 | 0.800 | 0.889 | 1.000 |
| overall | 16 | NON_RUNTIME | 6 | 0.375 | 0.018 | 0.375 | 0.034 | 1.000 | 0.375 | 0.545 | 1.000 |
| overall | 16 | RUNTIME | 10 | 0.625 | 0.147 | 0.625 | 0.238 | 0.833 | 0.625 | 0.714 | 0.756 |
| overall | 16 | FUSED | 13 | 0.812 | 0.034 | 0.812 | 0.065 | 0.867 | 0.812 | 0.839 | 1.000 |

## Per-Mutation Detection

| System | Mutation | Non-Runtime | Runtime | Fused |
|---|---|---:|---:|---:|
| astronomy-shop | AS-M01 | No | Yes | Yes |
| astronomy-shop | AS-M02 | Yes | No | Yes |
| astronomy-shop | AS-M03 | Yes | Yes | Yes |
| astronomy-shop | AS-M04 | No | No | No |
| astronomy-shop | AS-M05 | No | Yes | Yes |
| astronomy-shop | AS-M06 | No | Yes | Yes |
| eshop | ES-M01 | No | Yes | Yes |
| eshop | ES-M02 | Yes | No | Yes |
| eshop | ES-M03 | Yes | Yes | Yes |
| eshop | ES-M04 | No | No | No |
| eshop | ES-M05 | No | Yes | Yes |
| teastore | TS-M01 | No | Yes | Yes |
| teastore | TS-M02 | Yes | No | Yes |
| teastore | TS-M03 | Yes | Yes | Yes |
| teastore | TS-M04 | No | No | No |
| teastore | TS-M05 | No | Yes | Yes |

## Reproducibility

The suite manifest explicitly defines the case set. Each case includes SHA-256 digests of its baseline, contracts, mutation oracle, and evidence artifacts. The implementation fingerprint covers the ArchitectureDrift Python sources and pyproject.toml.
