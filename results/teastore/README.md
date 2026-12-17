# TeaStore

[All experiments](../README.md) · [Download the combined CSV](mutations.csv) · [Historical report](../real-experiments/teastore/suite-report.md) · [Current report](../jss/phase5-v1/report.md)

Each row represents one controlled mutation. Select its ID to inspect the case, or its change to read the oracle. A dash means the mutation was outside that release.

| Mutation | Intended change | ICSA | JSS 1 | JSS 3 | JSS 5 Union | JSS 5 ECAC |
|---|---|---|---|---|---|---|
| [TS-M01](../../cases/jss/phase4-v1/teastore/TS-M01.yaml) | [Add auth CALLS recommender](../../mutations/teastore/TS-M01.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M02](../../cases/jss/phase4-v1/teastore/TS-M02.yaml) | [Add auth CALLS image](../../mutations/teastore/TS-M02.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M03](../../cases/jss/phase4-v1/teastore/TS-M03.yaml) | [Add recommender CALLS auth](../../mutations/teastore/TS-M03.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M04](../../cases/jss/phase4-v1/teastore/TS-M04.yaml) | [Add image CALLS recommender](../../mutations/teastore/TS-M04.yaml) | Miss | Miss | Miss | Miss | Miss |
| [TS-M05](../../cases/jss/phase4-v1/teastore/TS-M05.yaml) | [Add persistence CALLS auth](../../mutations/teastore/TS-M05.yaml) | Hit | Hit | Hit | Hit | Hit |
| [TS-M06](../../cases/jss/phase4-v1/teastore/TS-M06.yaml) | [Remove image DISCOVERS_VIA registry](../../mutations/teastore/TS-M06.yaml) | — | — | — | Miss | Miss |
| [TS-M07](../../cases/jss/phase4-v1/teastore/TS-M07.yaml) | [Add auth READS_FROM database](../../mutations/teastore/TS-M07.yaml) | — | — | — | Miss | Miss |
| [TS-M08](../../cases/jss/phase4-v1/teastore/TS-M08.yaml) | [Add image READS_FROM database](../../mutations/teastore/TS-M08.yaml) | — | — | — | Miss | Miss |
| [TS-M09](../../cases/jss/phase4-v1/teastore/TS-M09.yaml) | [Add image EXPOSES_TO loopback-host](../../mutations/teastore/TS-M09.yaml) | — | — | — | Miss | Miss |
| [TS-M10](../../cases/jss/phase4-v1/teastore/TS-M10.yaml) | [Add recommender CALLS image](../../mutations/teastore/TS-M10.yaml) | — | — | — | Hit | Hit |
| [TS-M11](../../cases/jss/phase4-v2/teastore/TS-M11.yaml) | [Add image CALLS auth](../../mutations/teastore/TS-M11.yaml) | — | — | — | Hit | Hit |

ICSA used pooled evidence. JSS 1 compared paired observations. JSS 3 shows the expanded source profile. JSS 5 requires all expected edits and newly observed target violations in the full view. A hit alone cannot confirm an introduction.

The CSV separates reference matches, paired hits and confirmed declarations for both methods. It also lists repository paths for patches and both trace roles. See the [release guide](../README.md) for scoring rules and intermediate analyses.
