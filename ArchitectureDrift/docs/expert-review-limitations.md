# Outstanding recommendations from design review

The [initial ratings](../results/study/expert-validation-v1/README.md) and
[consensus outcomes](../results/study/supplementary-reviewed-v1/validation/consensus.csv)
complete the human assessment. Each case below retains a revision request. The summaries
draw on the [public design ledger](../results/study/expert-validation-v1/decisions.csv),
[patch anchors and workload records](../results/study/supplementary-v1/validation/adjudication-preparation.csv)
and the consensus findings. The archived implementations, contracts and labels remain unchanged.

## Activation and runtime evidence

The two definitive target labels are unavailable in the hypothetical analysis. A blank workload
verification field means that verification is unavailable. It cannot establish whether a path ran.

| Mutation and contract | Concern and evidence limitation | Interpretation | Recommended future improvement | Current status |
|---|---|---|---|---|
| AS-M02 · AS-C002 | Payment can contact shipping only with the first `x-archdrift-as-m02` metadata value set to true and a configured `SHIPPING_ADDR`. The source endpoint remains unresolved and workload verification is unavailable. | Structural support cannot attribute a request to that gated branch. | Record the endpoint and trigger separately, verify charge handling and correlate a shipping request with the triggering transaction. | Technical revision deferred to future work |
| AS-M04 · AS-C004 | The cart path requires a GetCart request with `x-archdrift-as-m04=true`. Workload verification is unavailable. | A missing recommendation span leaves activation uncertain. | Preserve request metadata, workload completion and a matching downstream event. | Technical revision deferred to future work |

## Declaration semantics and architectural intent

A binding declares a dependency within a descriptor language. A call site can support a
potential interaction. A matching request, event or trace can establish an observed interaction
under the exercised workload. Configuration alone cannot show that a client invoked the endpoint.
The five SATISFIED expectations therefore enter [scenario E](final-empirical-summary.md#6-sensitivity-and-robustness)
only as hypothetical substitutions. They supply no runtime verdict.

| Mutation and contract | Concern and evidence limitation | Interpretation | Recommended future improvement | Current status |
|---|---|---|---|---|
| AS-M08 · AS-C008 | Checkout gains a direct quote address while the shipping path remains declared. The patch adds no calling code. | A declared bypass can violate a mediation rule without demonstrating an executed bypass. | Specify both required legs and the direct exclusion for each evidence scope. Verify bypass traffic separately. | Technical revision deferred to future work |
| AS-M11 · AS-C011 | Recommendation gains `CURRENCY_ADDR` without a new invocation site. | The service can resolve a dependency whose use remains uncertain. | Separate the forbidden binding check from code and request checks. | Technical revision deferred to future work |
| ES-M02 · ES-C002 | The original structural proposal uses an AppHost reference from WebApp to Webhooks API. The initializer supplies configuration evidence only. | Treating the reference as a direct invocation would overstate its semantics. | Document the declared obligation and require separate support for a caller and its execution. | Technical revision deferred to future work |
| ES-M11 · ES-C011 | A Webhooks API project reference makes Catalog API discoverable without introducing a call site. | Service discovery alone cannot demonstrate a catalogue request. | Define the discovery boundary and separately trace any catalogue access. | Technical revision deferred to future work |
| TS-M11 · TS-C011 | The image service receives `AUTH_ADDR` through Compose. The edit provides no evidence of usage. | A declared edge can coexist with an unobserved runtime interaction. | Distinguish address availability, client code and observed authentication requests. | Technical revision deferred to future work |

## Conditional execution and trigger documentation

The consensus retained the original target expectations. A successful workload check does
not establish the occurrence of any specific request or event.

| Mutation and contract | Concern and evidence limitation | Interpretation | Recommended future improvement | Current status |
|---|---|---|---|---|
| ES-M04 · ES-C004 | The payment processor requires stock confirmation and `ARCHDRIFT_ES_M04_TRIGGER=true` to reach the Identity API liveness endpoint. | A missing request may reflect event delivery, the gate or telemetry. | Record trigger state and correlate the stock event with the downstream GET. | Technical revision deferred to future work |
| TS-M02 · TS-C002 | Login can reach the image service when `ARCHDRIFT_TS_M02_TRIGGER=true` and `IMAGE_ADDR` is populated. | A configured endpoint cannot establish that login exercised the branch. | Preserve the resolved address, trigger state and matching login and image requests. | Technical revision deferred to future work |
| TS-M04 · TS-C004 | The image readiness path in `getState()` depends on `ARCHDRIFT_TS_M04_TRIGGER=true` and a recommender endpoint. | Aggregate workload success leaves the conditional readiness call uncertain. | Record the gate and endpoint and correlate the state check with the recommender request. | Technical revision deferred to future work |
