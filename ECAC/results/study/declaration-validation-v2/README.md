# Supplementary Independent Validation of Declaration-Level Conformance Decisions

## Objective

This targeted supplementary validation examines whether both reviewers identified the violations that ECAC reported after enabling completeness certificates for explicit declarations.

## Case Selection

The study selected 3 certificate-enabled violation candidates. Each mutant has a supporting baseline. A comparison of validation IDs found no overlap with the 18 earlier expert-reviewed queries. The two cohorts cover 21 distinct queries excluding supporting baselines. Their results remain separate.

## Independent Assessment Procedure

The form asked reviewers to assess each version independently. The two submissions contain 6 case records and 12 verdicts. Each form was linked through its own entry in `case-mapping.json`. The evidence paths in both forms use the case IDs in that mapping. The CSV files preserve the submitted paths and wording. Reviewer B’s archived packet uses a different folder order. To locate the evidence, use `source_checks.archived_reviewer_b_folder_by_form_id` in [summary.json](summary.json).

## Inter-Rater Agreement

Verdict agreement was 3/3 (100%) for baselines and 2/3 (66.67%) for mutants. The reviewers agreed on declaration presence in 3/3 baselines and 2/3 mutants. Baseline verdict κ is undefined because both reviewers used a single shared category. Mutant verdict κ is 0 because observed and expected agreement coincide. Mean confidence on the five-point scale was 4.33 for A and 4.00 for B.

## Comparison with Certificate-Enabled ECAC

The comparison uses `Bounded` and `DECLARED` rows from [removal-analysis.csv](../completeness-v1/removal-analysis.csv). ECAC− denotes `ECAC` and ECAC+ denotes `ECAC with certificates`. A mutant counts as confirmed when ECAC− returns UNKNOWN, ECAC+ returns VIOLATED and both reviewers record VIOLATED. A confirmed transition also requires both reviewers to rate the baseline SATISFIED.

In [ecac-comparison.csv](ecac-comparison.csv), match fields compare ECAC+ with the reviewers. A disagreement leaves the joint verdict and its match field blank.

## Results

| Mutation | Contract | ECAC− | ECAC+ | Expert A | Expert B | Independent Confirmation |
| --- | --- | --- | --- | --- | --- | --- |
| AS-M07 | AS-C007 | UNKNOWN | VIOLATED | VIOLATED | VIOLATED | Yes |
| ES-M06 | ES-C006 | UNKNOWN | VIOLATED | VIOLATED | VIOLATED | Yes |
| TS-M06 | TS-C006 | UNKNOWN | VIOLATED | VIOLATED | UNKNOWN | No |

**Baselines.** Both reviewers and both ECAC variants returned SATISFIED for all 3 baselines. The 2 confirmed violations therefore represent 2 confirmed SATISFIED → VIOLATED transitions.

**Unresolved case.** Both reviewers marked the scope of TS-M06 as ambiguous. A recorded ABSENT and VIOLATED. B recorded INDETERMINATE and UNKNOWN, citing uncertainty about application defaults for `REGISTRY_HOST`. No adjudication was applied.

## Limitations

The submissions document reviewer IDs and decisions. They do not establish procedural independence or blinding. The rationales contain mutation IDs. The targeted sample supports descriptive comparisons only and provides no general estimates of precision, recall or accuracy.
