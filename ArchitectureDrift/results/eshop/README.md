# .NET eShop

[Study report](../report.md) · [All experiments](../README.md) · [Download the combined CSV](mutations.csv) · [Original cohort](../real-experiments/eshop/suite-report.md)

Each row represents one controlled mutation. Select its ID to inspect the case, or its change to read the oracle. A dash means the mutation was outside that release.

| Mutation | Intended change | Pooled | Paired | Expanded source | Naive Union | ECAC |
|---|---|---|---|---|---|---|
| [ES-M01](../../cases/study/acquisition-v1/eshop/ES-M01.yaml) | [Add basket-api CALLS catalog-api](../../mutations/eshop/ES-M01.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M02](../../cases/study/acquisition-v1/eshop/ES-M02.yaml) | [Add webapp CALLS webhooks-api](../../mutations/eshop/ES-M02.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M03](../../cases/study/acquisition-v1/eshop/ES-M03.yaml) | [Add ordering-api CALLS catalog-api](../../mutations/eshop/ES-M03.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M04](../../cases/study/acquisition-v1/eshop/ES-M04.yaml) | [Add payment-processor CALLS identity-api](../../mutations/eshop/ES-M04.yaml) | Miss | Miss | Miss | Miss | Miss |
| [ES-M05](../../cases/study/acquisition-v1/eshop/ES-M05.yaml) | [Add webhooksclient SUBSCRIBES_TO eventbus](../../mutations/eshop/ES-M05.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M06](../../cases/study/acquisition-v1/eshop/ES-M06.yaml) | [Remove webhooksclient CALLS webhooks-api](../../mutations/eshop/ES-M06.yaml) | — | — | — | Miss | Miss |
| [ES-M07](../../cases/study/acquisition-v1/eshop/ES-M07.yaml) | [Add ordering-api READS_FROM redis](../../mutations/eshop/ES-M07.yaml) | — | — | — | Miss | Miss |
| [ES-M08](../../cases/study/acquisition-v1/eshop/ES-M08.yaml) | [Add webapp READS_FROM redis](../../mutations/eshop/ES-M08.yaml) | — | — | — | Miss | Miss |
| [ES-M09](../../cases/study/acquisition-v1/eshop/ES-M09.yaml) | [Add catalog-api EXPOSES_TO external-http](../../mutations/eshop/ES-M09.yaml) | — | — | — | Miss | Miss |
| [ES-M10](../../cases/study/acquisition-v1/eshop/ES-M10.yaml) | [Add order-processor SUBSCRIBES_TO eventbus](../../mutations/eshop/ES-M10.yaml) | — | — | — | Miss | Miss |
| [ES-M11](../../cases/study/acquisition-v1/eshop/ES-M11.yaml) | [Add webhooks-api CALLS catalog-api](../../mutations/eshop/ES-M11.yaml) | — | — | — | Hit | Hit |

The first three columns of outcomes cover the original cohort. They show pooled target matches, paired changes and paired changes with expanded source analysis. The last two columns cover all mutations. Both methods require every expected edit and every target violation newly observed relative to baseline.

The CSV separates reference matches, paired hits and confirmed declarations for both methods. It also lists repository paths for patches and both trace roles. See the [data guide](../README.md) for scoring rules and supporting analyses.
