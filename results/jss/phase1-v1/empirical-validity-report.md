# JSS Phase 1 empirical validity report

Offline reanalysis of 16 frozen pairs. No workloads were run. The historical results retain the original pooled trace analysis. Each observation below uses only the evidence for its own role.

| Mode | Historical matches | Comparable pairs | Paired matches | Confirmed new declarations | Uncertain matches |
|---|---:|---:|---:|---:|---:|
| NON_RUNTIME | 6/16 | 16/16 | 6/16 | 6/16 | 0/16 |
| RUNTIME | 10/16 | 16/16 | 10/16 | 0/16 | 10/16 |
| FUSED | 13/16 | 16/16 | 13/16 | 6/16 | 7/16 |

A paired match requires all oracle contract IDs and structural additions to be newly observed. A match alone cannot establish introduction. A confirmed declaration requires comparable pinned and mutant descriptors covering both endpoints and a new configuration-backed relation. Confirmation applies only to the declaration within the acquisition profile. Source matches indicate potential interactions. Runtime spans establish observations under the recorded workload. Neither silence nor a graph-level SATISFIED verdict proves architectural absence.

## Micro-aggregated detection

| Mode | Measure | TP | FP | FN | Predicted | Expected | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NON_RUNTIME | Historical contracts | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| NON_RUNTIME | Newly observed contracts | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| NON_RUNTIME | Confirmed declaration contracts | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| NON_RUNTIME | Historical structural | 6 | 328 | 10 | 334 | 16 | 0.018 | 0.375 | 0.034 |
| NON_RUNTIME | Paired nodes and relations | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| NON_RUNTIME | Paired relations | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| NON_RUNTIME | Confirmed declarations | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| RUNTIME | Historical contracts | 10 | 2 | 6 | 12 | 16 | 0.833 | 0.625 | 0.714 |
| RUNTIME | Newly observed contracts | 10 | 0 | 6 | 10 | 16 | 1.000 | 0.625 | 0.769 |
| RUNTIME | Confirmed declaration contracts | 0 | 0 | 16 | 0 | 16 | N/A | 0.000 | N/A |
| RUNTIME | Historical structural | 10 | 58 | 6 | 68 | 16 | 0.147 | 0.625 | 0.238 |
| RUNTIME | Paired nodes and relations | 10 | 6 | 6 | 16 | 16 | 0.625 | 0.625 | 0.625 |
| RUNTIME | Paired relations | 10 | 3 | 6 | 13 | 16 | 0.769 | 0.625 | 0.690 |
| RUNTIME | Confirmed declarations | 0 | 0 | 16 | 0 | 16 | N/A | 0.000 | N/A |
| FUSED | Historical contracts | 13 | 2 | 3 | 15 | 16 | 0.867 | 0.812 | 0.839 |
| FUSED | Newly observed contracts | 13 | 0 | 3 | 13 | 16 | 1.000 | 0.812 | 0.897 |
| FUSED | Confirmed declaration contracts | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |
| FUSED | Historical structural | 13 | 370 | 3 | 383 | 16 | 0.034 | 0.812 | 0.065 |
| FUSED | Paired nodes and relations | 13 | 1 | 3 | 14 | 16 | 0.929 | 0.812 | 0.867 |
| FUSED | Paired relations | 13 | 1 | 3 | 14 | 16 | 0.929 | 0.812 | 0.867 |
| FUSED | Confirmed declarations | 6 | 0 | 10 | 6 | 16 | 1.000 | 0.375 | 0.545 |

Precision uses all predicted additions. Recall uses every oracle positive in comparable pairs, including undetected and unevaluable targets. F1 is their harmonic mean. N/A indicates an undefined ratio. A missing modality makes its pair and the full fusion comparison unavailable. Those cases remain in the cohort. A false positive here means unmatched to the oracle. It need not be a reconstruction error. No true-negative universe is assumed. No removal is inferred from trace silence.

## Attribution by case

### NON_RUNTIME

- **Confirmed declarations** — AS-M02, AS-M03, ES-M02, ES-M03, TS-M02, TS-M03
- **Uncertain introductions** — none
- **Undetected targets** — AS-M01, AS-M04, AS-M05, AS-M06, ES-M01, ES-M04, ES-M05, TS-M01, TS-M04, TS-M05
- **Unavailable pairs** — none

### RUNTIME

- **Confirmed declarations** — none
- **Uncertain introductions** — AS-M01, AS-M03, AS-M05, AS-M06, ES-M01, ES-M03, ES-M05, TS-M01, TS-M03, TS-M05
- **Undetected targets** — AS-M02, AS-M04, ES-M02, ES-M04, TS-M02, TS-M04
- **Unavailable pairs** — none

### FUSED

- **Confirmed declarations** — AS-M02, AS-M03, ES-M02, ES-M03, TS-M02, TS-M03
- **Uncertain introductions** — AS-M01, AS-M05, AS-M06, ES-M01, ES-M05, TS-M01, TS-M05
- **Undetected targets** — AS-M04, ES-M04, TS-M04
- **Unavailable pairs** — none

## AS-C001 in the recorded checkout calls

**AS-M02**
- Baseline has 1 supporting span. `trace:1c4bac9b6d5affe7965da04947b0c1fd/span:cfca12f44d7288f8`
- Mutant has 1 supporting span. `trace:d97e78701859cdf8e674c63481dc4575/span:96517f933088691e`

The checkout → recommendation call was already present in this baseline. It remains a conformance violation and contributes no newly observed contract prediction. Its origin is unresolved.

**AS-M03**
- Baseline has 1 supporting span. `trace:2ca7d3a5af77c14fd2ca4acaf24aab15/span:95895bb82d972a59`
- Mutant has 2 supporting spans. `trace:e338f6717bc322d9de764b6a5826de16/span:178e3bc101b85e0c`, `trace:f892ccba6a8d7bb8e9e480ed43ae7ee8/span:a5524b1993ba23e4`

The checkout → recommendation call was already present in this baseline. It remains a conformance violation and contributes no newly observed contract prediction. Its origin is unresolved.

## Structural discrepancies

Each graph in the JSON includes node and relation coverage against the curated reference, all extra and unobserved identities, support types and graph verdicts. The following manual review uses the locked sources. Labels never affect scoring. Other unmatched edges remain unadjudicated.

| Mode | Role | Reference relations observed | Extra relations | Graph checks evaluable | Violations |
|---|---|---:|---:|---:|---:|
| NON_RUNTIME | baseline | 135/135 | 257 | 86/86 | 0 |
| NON_RUNTIME | mutant | 135/135 | 263 | 86/86 | 6 |
| RUNTIME | baseline | 74/135 | 41 | 62/86 | 2 |
| RUNTIME | mutant | 76/135 | 52 | 65/86 | 12 |
| FUSED | baseline | 135/135 | 298 | 86/86 | 2 |
| FUSED | mutant | 135/135 | 312 | 86/86 | 15 |

Counts sum over comparable case pairs. Repeated baseline evidence contributes once per pair. Graph evaluability depends on node presence and cannot establish evidence completeness.

- astronomy-shop (reference omission) `checkout PUBLISHES_TO kafka`. src/checkout/main.go lines 671–686 and 729–739 send Kafka messages and create producer spans.
- eshop (reference omission) `basket-api CALLS identity-api, ordering-api CALLS identity-api, webapp CALLS identity-api`. src/eShop.AppHost/Program.cs lines 34, 45 and 78 configure the identity endpoint. Baseline client spans corroborate use.
- eshop (reference omission) `ordering-api PUBLISHES_TO eventbus`. src/Ordering.API/Application/IntegrationEvents/OrderingIntegrationEventService.cs line 24 publishes via the event bus. The pinned capability predates the ES-M05 trace difference.
- teastore (reconstruction error) `persistence CALLS db`. examples/docker/docker-compose_default.yaml sets DB_HOST=db and DB_PORT=3306. EMFManager.java line 47 uses JDBC MySQL. The profile names the datastore database, leaving db typed as a service.

### Unmatched paired additions

- AS-M01 RUNTIME includes recommendation, frontend CALLS product-catalog, recommendation CALLS product-catalog.
- ES-M05 RUNTIME includes eventbus, webhooksclient, ordering-api PUBLISHES_TO eventbus.
- ES-M05 FUSED includes ordering-api PUBLISHES_TO eventbus.

## Evidence and limits

- Checked 144 historical input entries against the master SHA-256 manifest, including repeated inputs. The inventory also hashes ancillary files outside that manifest.
- The original pairs lacked normalized baseline snapshots. Reacquired 3 shared snapshots offline with the original profiles and verified pins. The acquisition records identify the rules and configuration. 16/16 pairs have matching declared resources, types and descriptor names. This check cannot establish exhaustive source coverage or identical deployment environments.
- The original static runner did not apply the recommendation profile exclusions. Archived Astronomy Shop scans list demo_pb2.py and demo_pb2_grpc.py. Neither contributed a finding. Reacquisition preserved the original runner behavior.
- **Missing or unverifiable analysis inputs** — none.
- 20/32 execution records report a successful workload. 20/32 bind the trace by digest. Record checks ignore all detector flags. No baseline span identity overlaps a mutant capture.
- Cases without independent workload or trace-hash confirmation include AS-M01, AS-M02, AS-M03, AS-M04, AS-M05, AS-M06. The Astronomy Shop records document preparation. They cannot verify the running image or the cause of AS-C001.
- Byte-identical baseline groups are ES-M03, ES-M04, ES-M05 and TS-M01, TS-M02, TS-M03, TS-M04, TS-M05. These cases share observations and cannot be treated as independent trials.
- No finite trace here establishes exhaustive interaction coverage. Misses and uncertain matches remain in the results. No new runtime execution was attempted.
