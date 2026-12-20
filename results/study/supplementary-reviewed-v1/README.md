# Reviewed supplementary analysis v1

The [numerical reference](../../../docs/final-empirical-summary.md) and
[deferred recommendations](../../../docs/expert-review-limitations.md) describe the closed
campaign. All 33 mutation pairs across Astronomy Shop, eShop and TeaStore remain
in the [primary analysis](sensitivity/primary.csv). The expanded source, deployment and runtime
observations and original target labels are unchanged. No new subject execution took place.

## Completed human assessments

Reviewer A (software architect) and reviewer B (senior software engineer) rated the designs
independently.
The [original votes](../expert-validation-v1/README.md) matched on 30/33
designs (unweighted κ = 0.7648). Both accepted 23.
The [consensus meeting](validation/consensus.csv) covered all 10 other designs.
All 10 still require technical revision. None was rejected.
The meeting produced one decision per case, so no second agreement statistic applies.
The null final acceptance count in [summary.json](summary.json) reflects outstanding work.

The same two reviewers independently rated 18 distinct blinded declaration
queries before reconciliation. Their 36 individual ratings are separate
from the 36 experimental rows in the
[existing mapping](../supplementary-v1/validation/declaration-context-mapping.csv).
The [matrix](validation/confusion-matrix.csv) has A in rows and B in columns.
The combined reviews agreed with the bounded verdicts on
18/18 queries.
Both reviewers assigned SATISFIED throughout. Observed and expected agreement were 100%.
Unweighted κ is undefined (JSON null in the [agreement record](validation/agreement.json)).
The small, single-category sample and prior exposure limit interpretation. Agreement cannot
establish accuracy or discrimination between satisfied and violated cases.

## Comparisons

The [sensitivity table](sensitivity/reference-label-sensitivity.csv) preserves A (original),
B (positive targets only), C (documented baseline exclusions) and D (independent structural
labels unavailable). E is hypothetical. It substitutes 5 SATISFIED targets,
excludes 2 unresolved targets and retains 3 unchanged
meeting targets. A binding alone does not establish invocation or runtime conformance.
Blank ratios are unavailable. The [accepted subset](sensitivity/accepted-designs.csv)
uses only initial joint acceptances with original labels. This post-hoc selection can be biased.
[Differences](sensitivity/differences.csv) subtract A from each alternative. Rate differences
use proportions. The historical sensitivity analysis covers three structural methods.

Unchanged analyses remain in their verified archives. See the
[ablations](../evaluation-v1/ablations.csv), [completeness](../completeness-v1/report.md),
[certificate audit](../supplementary-v1/certificates/certificate-independence.md),
[misses](../supplementary-v1/diagnostics/mutation-failure-analysis.md),
[comparator](../supplementary-v1/baselines/reflexion-baseline.md) and
[paired statistics](../supplementary-v1/sensitivity/statistical-summary.md).
Earlier human review status statements describe those releases only.

## Reproduction

Run `python tools/reviewed_study.py --verify` from the repository root to check the
[manifest](manifest.json), public parents, design votes, aggregate consistency and scoring.
For regeneration with the private records follow the
[protected replay instructions](../../../docs/reproduction.md#reviewed-supplement).
Public verification cannot authenticate private
ratings or reasons. [Input hashes](input-hashes.json) distinguish the earlier workbook digests,
current Excel exports and normalized CSV bytes. The reviewer file digests differ across
exports. The decision comparison, combined rationales and matrix reproduce exactly.
