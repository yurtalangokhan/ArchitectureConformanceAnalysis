# Supplementary offline analysis

Start with [findings](scientific-summary.md), [limitations](limitations.md) and
[reproduction](../../../docs/reproduction.md#supplementary-analysis).
The [structural](../evaluation-v1/report.md), [declaration](../completeness-v1/report.md)
and [design review](../expert-validation-v1/README.md) archives remain intact.

| Question | Analysis |
|---|---|
| Which design decisions are pending? | [Expert validation](validation/expert-validation.md) |
| Which queries were checked? | [Validation](validation/declaration-validation.md) |
| How do labels affect scores? | [Sensitivity](sensitivity/ground-truth-sensitivity.md) |
| What varies across systems? | [System effects](sensitivity/statistical-summary.md) |
| What do the certificates cover? | [Independence audit](certificates/certificate-independence.md) |
| Why were edits missed? | [Mutation diagnostics](diagnostics/mutation-failure-analysis.md) |
| Which decisions changed? | [Abstention](decisions/abstention-analysis.md) |
| Which policies are comparable? | [Reflexion baseline](baselines/reflexion-baseline.md) |

[Summary](summary.json) reports counts and proportions. The [manifest](manifest.json)
binds all generated files except itself. [Inputs](input-hashes.json) use raw SHA-256
for artifacts and LF normalization for code and the public expert exports. Imported
private records are identified by digest only. No raw submissions are distributed.
