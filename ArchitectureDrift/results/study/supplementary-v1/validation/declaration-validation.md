# Validation of bounded decisions

[All 76 assessments](declaration-context-mapping.csv) map to
[39 distinct queries](declaration-contexts.csv). Identity includes the system,
revision, exact descriptor bytes, companion inputs, acquisition profile and identity domain,
direct language, intent and normalized contract including selectors, exclusions and endpoints.
Role, observation IDs and unrelated source patches remain in the mapping. Identical
descriptor bytes under the same configuration pose the same syntactic question.
Different descriptors remain distinct even if only unrelated services changed.
Baseline and mutant context counts overlap when a patch leaves the descriptor unchanged.

The 43 transitions include 7 signed patch labels.
The other 36 rows reduce to 18 review tasks. Source-specific context
counts overlap on 3 queries. Prior labels stay attached to
their original pairs. The [findings](declaration-validation.csv) keep additional human
records separate even in the event of disagreement. There are 0 rows
without any applicable reference and 18 contexts awaiting
a definitive human response. Existing human design ratings are outside this population.

The direct check replays descriptor hunks against preimages and scans the pinned text
before joining verdicts. It inspects explicit service environment blocks, imported defaults,
overlay overrides, registry hosts and direct project reference arguments. Mediation checks
both required legs and the prohibited bypass. Unsupported syntax leaves a blank finding.
The check shares the archived artifacts, policy and identifier assumptions. Its scope
excludes alternate environments, helper behavior, actual calls and global absence.
Automated consistency does not establish independent accuracy. The blind packet omits
predictions and issue summaries. Reviewer independence requires external confirmation.
