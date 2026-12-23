# Independent review pending

The [blank template](ground-truth-review-template.csv) contains 33 proposals. No responses or independent
validation are claimed. Percentage agreement and Cohen's kappa are unavailable.

Recruit at least two independent architecture experts. Give each a separate copy of only the
directory produced by the first command. Keep the publication results out of the packet.

~~~powershell
python tools/completeness_review.py --packet workspaces/blind-review
python tools/completeness_review.py --compare workspaces/reviewer-a.csv workspaces/reviewer-b.csv
~~~

Pair by mutation ID. Report nominal, unweighted agreement over complete pairs. A missing row
or blank decision is missing, never a disagreement. No pairs means both metrics are undefined.
Unit expected agreement makes kappa undefined. With more reviewers report each pair separately.
Preserve disagreements and confidence levels for adjudication. No test of independence is implied.
