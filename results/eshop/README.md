# .NET eShop

[All experiments](../README.md) · [Download the combined CSV](mutations.csv) · [Historical report](../real-experiments/eshop/suite-report.md) · [Current report](../jss/phase5-v1/report.md)

Each row represents one controlled mutation. Select its ID to inspect the case, or its change to read the oracle. A dash means the mutation was outside that release.

| Mutation | Intended change | ICSA | JSS 1 | JSS 3 | JSS 5 Union | JSS 5 ECAC |
|---|---|---|---|---|---|---|
| [ES-M01](../../cases/jss/phase4-v1/eshop/ES-M01.yaml) | [Add basket-api CALLS catalog-api](../../mutations/eshop/ES-M01.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M02](../../cases/jss/phase4-v1/eshop/ES-M02.yaml) | [Add webapp CALLS webhooks-api](../../mutations/eshop/ES-M02.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M03](../../cases/jss/phase4-v1/eshop/ES-M03.yaml) | [Add ordering-api CALLS catalog-api](../../mutations/eshop/ES-M03.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M04](../../cases/jss/phase4-v1/eshop/ES-M04.yaml) | [Add payment-processor CALLS identity-api](../../mutations/eshop/ES-M04.yaml) | Miss | Miss | Miss | Miss | Miss |
| [ES-M05](../../cases/jss/phase4-v1/eshop/ES-M05.yaml) | [Add webhooksclient SUBSCRIBES_TO eventbus](../../mutations/eshop/ES-M05.yaml) | Hit | Hit | Hit | Hit | Hit |
| [ES-M06](../../cases/jss/phase4-v1/eshop/ES-M06.yaml) | [Remove webhooksclient CALLS webhooks-api](../../mutations/eshop/ES-M06.yaml) | — | — | — | Miss | Miss |
| [ES-M07](../../cases/jss/phase4-v1/eshop/ES-M07.yaml) | [Add ordering-api READS_FROM redis](../../mutations/eshop/ES-M07.yaml) | — | — | — | Miss | Miss |
| [ES-M08](../../cases/jss/phase4-v1/eshop/ES-M08.yaml) | [Add webapp READS_FROM redis](../../mutations/eshop/ES-M08.yaml) | — | — | — | Miss | Miss |
| [ES-M09](../../cases/jss/phase4-v1/eshop/ES-M09.yaml) | [Add catalog-api EXPOSES_TO external-http](../../mutations/eshop/ES-M09.yaml) | — | — | — | Miss | Miss |
| [ES-M10](../../cases/jss/phase4-v1/eshop/ES-M10.yaml) | [Add order-processor SUBSCRIBES_TO eventbus](../../mutations/eshop/ES-M10.yaml) | — | — | — | Miss | Miss |
| [ES-M11](../../cases/jss/phase4-v1/eshop/ES-M11.yaml) | [Add webhooks-api CALLS catalog-api](../../mutations/eshop/ES-M11.yaml) | — | — | — | Hit | Hit |

ICSA used pooled evidence. JSS 1 compared paired observations. JSS 3 shows the expanded source profile. JSS 5 requires all expected edits and newly observed target violations in the full view. A hit alone cannot confirm an introduction.

The CSV separates reference matches, paired hits and confirmed declarations for both methods. It also lists repository paths for patches and both trace roles. See the [release guide](../README.md) for scoring rules and intermediate analyses.
