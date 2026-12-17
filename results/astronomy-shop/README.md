# OpenTelemetry Astronomy Shop

[All experiments](../README.md) · [Download the combined CSV](mutations.csv) · [Historical report](../real-experiments/astronomy-shop/suite-report.md) · [Current report](../jss/phase5-v1/report.md)

Each row represents one controlled mutation. Select its ID to inspect the case, or its change to read the oracle. A dash means the mutation was outside that release.

| Mutation | Intended change | ICSA | JSS 1 | JSS 3 | JSS 5 Union | JSS 5 ECAC |
|---|---|---|---|---|---|---|
| [AS-M01](../../cases/jss/phase4-v1/astronomy-shop/AS-M01.yaml) | [Add checkout CALLS recommendation](../../mutations/astronomy-shop/AS-M01.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M02](../../cases/jss/phase4-v1/astronomy-shop/AS-M02.yaml) | [Add payment CALLS shipping](../../mutations/astronomy-shop/AS-M02.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M03](../../cases/jss/phase4-v1/astronomy-shop/AS-M03.yaml) | [Add frontend CALLS payment](../../mutations/astronomy-shop/AS-M03.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M04](../../cases/jss/phase4-v1/astronomy-shop/AS-M04.yaml) | [Add cart CALLS recommendation](../../mutations/astronomy-shop/AS-M04.yaml) | Miss | Miss | Miss | Miss | Miss |
| [AS-M05](../../cases/jss/phase4-v1/astronomy-shop/AS-M05.yaml) | [Add frontend PUBLISHES_TO kafka](../../mutations/astronomy-shop/AS-M05.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M06](../../cases/jss/phase4-v1/astronomy-shop/AS-M06.yaml) | [Add checkout SUBSCRIBES_TO kafka](../../mutations/astronomy-shop/AS-M06.yaml) | Hit | Hit | Hit | Hit | Hit |
| [AS-M07](../../cases/jss/phase4-v1/astronomy-shop/AS-M07.yaml) | [Remove frontend CALLS ad](../../mutations/astronomy-shop/AS-M07.yaml) | — | — | — | Miss | Miss |
| [AS-M08](../../cases/jss/phase4-v1/astronomy-shop/AS-M08.yaml) | [Add checkout CALLS quote](../../mutations/astronomy-shop/AS-M08.yaml) | — | — | — | Hit | Hit |
| [AS-M09](../../cases/jss/phase4-v1/astronomy-shop/AS-M09.yaml) | [Add frontend-proxy ROUTES_TO quote<br>quote EXPOSES_TO public-ingress](../../mutations/astronomy-shop/AS-M09.yaml) | — | — | — | Miss | Miss |
| [AS-M10](../../cases/jss/phase4-v1/astronomy-shop/AS-M10.yaml) | [Add accounting PUBLISHES_TO kafka](../../mutations/astronomy-shop/AS-M10.yaml) | — | — | — | Miss | Miss |
| [AS-M11](../../cases/jss/phase4-v1/astronomy-shop/AS-M11.yaml) | [Add recommendation CALLS currency](../../mutations/astronomy-shop/AS-M11.yaml) | — | — | — | Hit | Hit |

ICSA used pooled evidence. JSS 1 compared paired observations. JSS 3 shows the expanded source profile. JSS 5 requires all expected edits and newly observed target violations in the full view. A hit alone cannot confirm an introduction.

The CSV separates reference matches, paired hits and confirmed declarations for both methods. It also lists repository paths for patches and both trace roles. See the [release guide](../README.md) for scoring rules and intermediate analyses.
