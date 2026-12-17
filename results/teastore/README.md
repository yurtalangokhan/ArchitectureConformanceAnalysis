# TeaStore

[Study report](../report.md) · [All experiments](../README.md) · [Download the combined CSV](mutations.csv) · [Original cohort](../real-experiments/teastore/suite-report.md)

Each row represents one controlled mutation. Select its ID to inspect the case, or its change to read the oracle. A dash means the mutation was outside that release.

| Mutation | Intended change | Pooled | Paired | Expanded source | Naive Union | ECAC |
|---|---|---|---|---|---|---|
| [TS-M01](../../cases/study/acquisition-v1/teastore/TS-M01.yaml) | [Add auth CALLS recommender](../../mutations/teastore/TS-M01.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M02](../../cases/study/acquisition-v1/teastore/TS-M02.yaml) | [Add auth CALLS image](../../mutations/teastore/TS-M02.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M03](../../cases/study/acquisition-v1/teastore/TS-M03.yaml) | [Add recommender CALLS auth](../../mutations/teastore/TS-M03.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M04](../../cases/study/acquisition-v1/teastore/TS-M04.yaml) | [Add image CALLS recommender](../../mutations/teastore/TS-M04.yaml) | Miss | Miss | Miss | Miss | Miss |
| [TS-M05](../../cases/study/acquisition-v1/teastore/TS-M05.yaml) | [Add persistence CALLS auth](../../mutations/teastore/TS-M05.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M06](../../cases/study/acquisition-v1/teastore/TS-M06.yaml) | [Remove image DISCOVERS_VIA registry](../../mutations/teastore/TS-M06.yaml) | — | — | — | Miss | Miss |
| [TS-M07](../../cases/study/acquisition-v1/teastore/TS-M07.yaml) | [Add auth READS_FROM database](../../mutations/teastore/TS-M07.yaml) | — | — | — | Miss | Miss |
| [TS-M08](../../cases/study/acquisition-v1/teastore/TS-M08.yaml) | [Add image READS_FROM database](../../mutations/teastore/TS-M08.yaml) | — | — | — | Miss | Miss |
| [TS-M09](../../cases/study/acquisition-v1/teastore/TS-M09.yaml) | [Add image EXPOSES_TO loopback-host](../../mutations/teastore/TS-M09.yaml) | — | — | — | Miss | Miss |
| [TS-M10](../../cases/study/acquisition-v1/teastore/TS-M10.yaml) | [Add recommender CALLS image](../../mutations/teastore/TS-M10.yaml) | — | — | — | Hit | Hit |
| [TS-M11](../../cases/study/acquisition-v2/teastore/TS-M11.yaml) | [Add image CALLS auth](../../mutations/teastore/TS-M11.yaml) | — | — | — | Hit | Hit |

The first three columns of outcomes cover the original cohort. They show pooled target matches, paired changes and paired changes with expanded source analysis. The last two columns cover all mutations. Both methods require every expected edit and every target violation newly observed relative to baseline.

The CSV separates reference matches, paired hits and confirmed declarations for both methods. It also lists repository paths for patches and both trace roles. See the [data guide](../README.md) for scoring rules and supporting analyses.
