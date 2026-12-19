# Structural label sensitivity

[A](reference-label-sensitivity.csv) uses the frozen mutant targets and assumes satisfaction
elsewhere. B retains targets alone. Precision, specificity and false violation rates require
negative labels. C excludes the same documented baseline cases for every method using
[the earlier FUSED ledger](../../baseline-v1/baseline-violations.csv). This is observational
selection based on recorded positive support. Unsupported baseline inferences such as
Naive Union on ES-C008 do not qualify. No case has been relabelled for A through C.

[Transitions](baseline-aware-cases.csv) distinguish persistence and new observations.
AS-M02 and AS-M03 both retain checkout to recommendation runtime spans on AS-C001.
These count as incorrect violations under A despite predating the intervention. ES-M06
removes an AppHost reference. The retained source client at line 19 still witnesses
a potential interaction, producing structural satisfaction on ES-C006 against a positive
target. See the support IDs in [witnesses](../../evaluation-v1/witnesses.json).
Loss of evidence leaves an unresolved transition unless the later verdict is definitive.
A newly observed violation need not have been introduced by the patch.

D has no independently labelled structural subset. The
[bounded findings](../validation/declaration-validation.md)
address a different intent. Design ratings cannot fill this gap. E is emitted only for
explicit adjudicated target changes. It preserves the original non-target assumptions.
Blank metrics are unavailable. Recall divides correct violations by all positive targets,
conditional accuracy divides correct decisions by definitive decisions and effectiveness
uses the entire included population.
