# Pooled evidence in the original cohort

## Results

We evaluated 16 controlled mutations across Astronomy Shop, eShop, and TeaStore using frozen deployment, source-static, and runtime evidence. A case counts as fully detected when the evaluator reports every contract violation specified by its mutation oracle. Contract and structural counts are micro-aggregated across cases.

| Evidence | Detected | Rate | Contract TP | FP | FN | Precision | Recall | F1 | Evaluability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Non-Runtime | 6/16 | 37.50% | 6 | 0 | 10 | 1.000 | 0.375 | 0.545 | 1.000 |
| Runtime | 10/16 | 62.50% | 10 | 2 | 6 | 0.833 | 0.625 | 0.714 | 0.756 |
| Fused | 13/16 | 81.25% | 13 | 2 | 3 | 0.867 | 0.812 | 0.839 | 1.000 |

| Evidence | Structural TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Non-Runtime | 6 | 328 | 10 | 0.018 | 0.375 | 0.034 |
| Runtime | 10 | 58 | 6 | 0.147 | 0.625 | 0.238 |
| Fused | 13 | 370 | 3 | 0.034 | 0.812 | 0.065 |

| System | Non-Runtime | Runtime | Fused |
|---|---:|---:|---:|
| Astronomy Shop | 2/6 | 4/6 | 5/6 |
| eShop | 2/5 | 3/5 | 4/5 |
| TeaStore | 2/5 | 3/5 | 4/5 |

| Mutation | Non-Runtime | Runtime | Fused |
|---|---:|---:|---:|
| AS-M01 | No | Yes | Yes |
| AS-M02 | Yes | No | Yes |
| AS-M03 | Yes | Yes | Yes |
| AS-M04 | No | No | No |
| AS-M05 | No | Yes | Yes |
| AS-M06 | No | Yes | Yes |
| ES-M01 | No | Yes | Yes |
| ES-M02 | Yes | No | Yes |
| ES-M03 | Yes | Yes | Yes |
| ES-M04 | No | No | No |
| ES-M05 | No | Yes | Yes |
| TS-M01 | No | Yes | Yes |
| TS-M02 | Yes | No | Yes |
| TS-M03 | Yes | Yes | Yes |
| TS-M04 | No | No | No |
| TS-M05 | No | Yes | Yes |

The full per-system aggregates and per-case measurements are available in the [suite report](suite-report.md), [CSV](suite-summary.csv), and [result JSON](suite-result.json). The [suite manifest](suite-manifest.json) records the evaluator inputs and fingerprints.

## Discussion

Fusion detected 7 additional mutations relative to Non-Runtime (AS-M01, AS-M05, AS-M06, ES-M01, ES-M05, TS-M01, TS-M05) and 3 relative to Runtime (AS-M02, ES-M02, TS-M02). The two input views both detected AS-M03, ES-M03, TS-M03. The Fused detections equal the union of the input views in this suite. The missed cases were AS-M04, ES-M04, TS-M04.

The three M02 mutations were visible through configuration. Deployment evidence supported AS-M02 and TS-M02, and the eShop AppHost model supported ES-M02. For the M03 cases, deployment and source-code evidence both supported AS-M03, the AppHost model supported ES-M03, and deployment evidence supported TS-M03. Captured interactions supplied the seven Runtime-only detections. These comparisons measure the combined Non-Runtime view. The contribution of source-static analysis can be described from evidence support, and an independent detection rate for that channel would require a separate evaluation.

The three M04 mutations were deliberately gated. AS-M04 added a cart-to-recommendation gRPC call behind a request header. ES-M04 added a payment-processor-to-identity HTTP call behind an environment flag in the stock-confirmation handler. TS-M04 added an image-to-recommender HTTP call behind an environment flag. The recorded workloads left these gates inactive, and the frozen Non-Runtime views contained none of the three target edges. Fusion uses the available observations, so all three edges remained undetected.

The two extra contract violations in both Runtime and Fused occurred in Astronomy Shop. AS-C001 flagged checkout-to-recommendation gRPC evidence in AS-M02 and AS-M03, whose mutation oracles specify other contracts. The corresponding AS-M02 baseline trace already contains that interaction. These entries count as false positives against the case-level mutation oracles. The trace evidence supports the observed interaction, and its occurrence in the AS-M02 baseline limits attribution to that mutation.

Runtime made 65 of 86 contract evaluations possible. Its 21 unavailable evaluations comprised one expected positive and 20 expected negatives. AS-C004 in AS-M04 was the unavailable positive because the Runtime view lacked the recommendation node. Fusion restored evaluability to 86 of 86 by supplying missing nodes and evidence. The three gated mutations remained undetected after that increase in evaluability. The unavailable positive is already included in the Runtime false-negative count.

Fused had the highest contract F1 and structural recall. Runtime had the highest structural precision and F1. Structural false positives are reconstructed relations outside the oracle's target delta relative to the reference graph. This count includes legitimate interactions omitted by the reference graph as well as any spurious edges. The contract and structural numbers therefore answer different questions.

The rates describe these 16 controlled changes under the selected releases, workloads, instrumentation, evidence profiles, and contracts. Several cases share a verified baseline capture, and inferences about general detection rates require more systems, workloads, and independently repeated runs. The intentionally inactive gates characterize coverage limits for these evidence profiles.
