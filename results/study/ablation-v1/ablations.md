# Evidence ablations on the original cohort

The [roster](corpus.csv) contains 32 controlled mutations. Only the 16 historical pairs contribute observations. The 16 additional designs have checked graph transformations and no execution results in this analysis.

## Paired changes

A match requires every expected relation addition and every target violation to be newly observed relative to the paired baseline. Confirmation is limited to new declarations with matched descriptor coverage. The remaining matches cannot establish when an interaction first became possible.

| Profile | Evidence | Scored / historical pairs | Matches / scored | Confirmed declarations / scored | Misses |
|---|---|---:|---:|---:|---|
| original | Source | 11/16 | 1/11 | 0/11 | AS-M01, AS-M02, AS-M04, AS-M05, AS-M06, ES-M01, ES-M02, ES-M03, ES-M04, ES-M05 |
| original | Deployment | 16/16 | 6/16 | 6/16 | AS-M01, AS-M04, AS-M05, AS-M06, ES-M01, ES-M04, ES-M05, TS-M01, TS-M04, TS-M05 |
| original | Runtime | 16/16 | 10/16 | 0/16 | AS-M02, AS-M04, ES-M02, ES-M04, TS-M02, TS-M04 |
| original | Source+Deployment | 11/16 | 4/11 | 4/11 | AS-M01, AS-M04, AS-M05, AS-M06, ES-M01, ES-M04, ES-M05 |
| original | Source+Runtime | 11/16 | 7/11 | 0/11 | AS-M02, AS-M04, ES-M02, ES-M04 |
| original | Deployment+Runtime | 16/16 | 13/16 | 6/16 | AS-M04, ES-M04, TS-M04 |
| original | Source+Deployment+Runtime | 11/16 | 9/11 | 4/11 | AS-M04, ES-M04 |
| expanded-v1 | Source | 16/16 | 1/16 | 0/16 | AS-M01, AS-M02, AS-M04, AS-M05, AS-M06, ES-M01, ES-M02, ES-M03, ES-M04, ES-M05, TS-M01, TS-M02, TS-M03, TS-M04, TS-M05 |
| expanded-v1 | Deployment | 16/16 | 6/16 | 6/16 | AS-M01, AS-M04, AS-M05, AS-M06, ES-M01, ES-M04, ES-M05, TS-M01, TS-M04, TS-M05 |
| expanded-v1 | Runtime | 16/16 | 10/16 | 0/16 | AS-M02, AS-M04, ES-M02, ES-M04, TS-M02, TS-M04 |
| expanded-v1 | Source+Deployment | 16/16 | 6/16 | 6/16 | AS-M01, AS-M04, AS-M05, AS-M06, ES-M01, ES-M04, ES-M05, TS-M01, TS-M04, TS-M05 |
| expanded-v1 | Source+Runtime | 16/16 | 10/16 | 0/16 | AS-M02, AS-M04, ES-M02, ES-M04, TS-M02, TS-M04 |
| expanded-v1 | Deployment+Runtime | 16/16 | 13/16 | 6/16 | AS-M04, ES-M04, TS-M04 |
| expanded-v1 | Source+Deployment+Runtime | 16/16 | 13/16 | 6/16 | AS-M04, ES-M04, TS-M04 |

## Matched source profile comparison

The original TeaStore profile had no source roots. Each comparison below uses only cases scored under both profiles. A newly available source scan expands coverage. It cannot by itself demonstrate an improvement on matched cases.

| Evidence | Common pairs | Original matches | Expanded matches | Gained | Lost |
|---|---:|---:|---:|---|---|
| Source | 11 | 1/11 | 1/11 | none | none |
| Source+Deployment | 11 | 4/11 | 4/11 | none | none |
| Source+Runtime | 11 | 7/11 | 7/11 | none | none |
| Source+Deployment+Runtime | 11 | 9/11 | 9/11 | none | none |

## Reading the evidence

Source denotes potential interactions, Deployment denotes declared dependencies and Runtime denotes observations from finite traces. The expanded profile replaces only the source observations. Deployment and runtime inputs stay fixed. Missing families leave a view unavailable. A relation that disappears from a view may still exist. Repeated profiles, views and shared baseline captures are dependent.

The [pair details](ablations.csv) retain baseline and mutant decisions, unexpected additions, persistent violations and unavailable families. The [contract metrics](comparison.csv) compare Naive Union and ECAC on each available mutant against the historical structural model. These are separate denominators from the paired changes. Unknown positives count against recall. Blank ratios have zero denominators.

The [input inventory](inputs.json) identifies the replay inputs. The [baseline audit](../baseline-v1/empirical-validity-report.md) describes the shared traces and gaps in historical execution records. No view certifies complete absence.
