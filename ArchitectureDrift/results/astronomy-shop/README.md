# OpenTelemetry Astronomy Shop

[Study report](../report.md) · [All experiments](../README.md) · [Download the combined CSV](mutations.csv) · [Original cohort](../real-experiments/astronomy-shop/suite-report.md)

Each row represents one controlled mutation. Select its ID to inspect the case, or its change to read the oracle. A dash means the mutation was outside that release.

| Mutation | Intended change | Pooled | Paired | Expanded source | Naive Union | ECAC |
|---|---|---|---|---|---|---|
| [AS-M01](../../cases/study/acquisition-v1/astronomy-shop/AS-M01.yaml) | [Add checkout CALLS recommendation](../../mutations/astronomy-shop/AS-M01.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M02](../../cases/study/acquisition-v1/astronomy-shop/AS-M02.yaml) | [Add payment CALLS shipping](../../mutations/astronomy-shop/AS-M02.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M03](../../cases/study/acquisition-v1/astronomy-shop/AS-M03.yaml) | [Add frontend CALLS payment](../../mutations/astronomy-shop/AS-M03.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M04](../../cases/study/acquisition-v1/astronomy-shop/AS-M04.yaml) | [Add cart CALLS recommendation](../../mutations/astronomy-shop/AS-M04.yaml) | Miss | Miss | Miss | Miss | Miss |
| [AS-M05](../../cases/study/acquisition-v1/astronomy-shop/AS-M05.yaml) | [Add frontend PUBLISHES_TO kafka](../../mutations/astronomy-shop/AS-M05.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M06](../../cases/study/acquisition-v1/astronomy-shop/AS-M06.yaml) | [Add checkout SUBSCRIBES_TO kafka](../../mutations/astronomy-shop/AS-M06.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M07](../../cases/study/acquisition-v1/astronomy-shop/AS-M07.yaml) | [Remove frontend CALLS ad](../../mutations/astronomy-shop/AS-M07.yaml) | — | — | — | Miss | Miss |
| [AS-M08](../../cases/study/acquisition-v1/astronomy-shop/AS-M08.yaml) | [Add checkout CALLS quote](../../mutations/astronomy-shop/AS-M08.yaml) | — | — | — | Hit | Hit |
| [AS-M09](../../cases/study/acquisition-v1/astronomy-shop/AS-M09.yaml) | [Add frontend-proxy ROUTES_TO quote<br>quote EXPOSES_TO public-ingress](../../mutations/astronomy-shop/AS-M09.yaml) | — | — | — | Miss | Miss |
| [AS-M10](../../cases/study/acquisition-v1/astronomy-shop/AS-M10.yaml) | [Add accounting PUBLISHES_TO kafka](../../mutations/astronomy-shop/AS-M10.yaml) | — | — | — | Miss | Miss |
| [AS-M11](../../cases/study/acquisition-v1/astronomy-shop/AS-M11.yaml) | [Add recommendation CALLS currency](../../mutations/astronomy-shop/AS-M11.yaml) | — | — | — | Hit | Hit |

The first three columns of outcomes cover the original cohort. They show pooled target matches, paired changes and paired changes with expanded source analysis. The last two columns cover all mutations. Both methods require every expected edit and every target violation newly observed relative to baseline.

The CSV separates reference matches, paired hits and confirmed declarations for both methods. It also lists repository paths for patches and both trace roles. See the [data guide](../README.md) for scoring rules and supporting analyses.
