# Acquisition results

The suite admits **32/32 unique mutations**. It preserves the 16 historical cases and includes 16/16 new primary runs. There are 6/6 valid additional executions and 6/6 valid fresh baselines.

Of 40 recorded attempts, 28 met the operational criteria. 12 failed, including failures before deployment. One of the admitted baselines was normalized offline from its fresh Kafka-profile capture after a diagnostic timeout. See [methods and limitations](method.md) and [all attempts](attempts.json).

## Primary runs

The fractions count expected additions observed in the mutant trace. The denominator is the number of added relations specified for that mutation. These are trace diagnostics. A missing call cannot confirm a removal. The [paired observations](observations.json) preserve additional changes, baseline overlap, source observations and declarations.

| Mutation | Profile | Execution | Expected additions seen | Other mutant-only edges |
|---|---|---|---|---|
| AS-M07 | core | verified fresh | removal inconclusive | 0 |
| AS-M08 | core | verified fresh | 0/1 | 0 |
| AS-M09 | proxy | verified fresh | 0/2 | 0 |
| AS-M10 | full | verified fresh | 0/1 | 0 |
| AS-M11 | core | verified fresh | 0/1 | 0 |
| ES-M06 | shop | verified fresh | removal inconclusive | 0 |
| ES-M07 | shop | verified fresh | 0/1 | 0 |
| ES-M08 | shop | verified fresh | 0/1 | 0 |
| ES-M09 | shop | verified fresh | 0/1 | 0 |
| ES-M10 | shop | verified fresh | 0/1 | 0 |
| ES-M11 | shop | verified fresh | 0/1 | 0 |
| TS-M06 | tea | verified fresh | removal inconclusive | 0 |
| TS-M07 | tea | verified fresh | 0/1 | 0 |
| TS-M08 | tea | verified fresh | 0/1 | 0 |
| TS-M09 | tea | verified fresh | 0/1 | 0 |
| TS-M10 | tea | verified fresh | 1/1 | 0 |

## Planned independent runs

Run 1 is the primary execution. TS-M10 run 3 has a second product request and a separate matching baseline. Fractions use the same diagnostic as above.

| Mutation | Valid runs | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|
| AS-M08 | 3/3 | 0/1 | 0/1 | 0/1 |
| ES-M08 | 3/3 | 0/1 | 0/1 | 0/1 |
| TS-M10 | 3/3 | 1/1 | 1/1 | 1/1 |

## Separate controls

- astronomy-shop · AS-C007 · SATISFIED
- astronomy-shop · benign offline · same nodes and edges
- eshop · ES-C006 · SATISFIED
- eshop · benign offline · same nodes and edges
- teastore · TS-C006 · SATISFIED
- teastore · benign offline · same nodes and edges

## Offline verification in PowerShell

```powershell
& .\results\study\acquisition-v1\reproduce.ps1
```
