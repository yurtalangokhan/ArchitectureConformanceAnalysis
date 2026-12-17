# Post-hoc removal analysis

Each cell runs from baseline to mutant. Bounded means the DECLARED query over the named
descriptor projection. Ordinary DECLARED also admits other declaration languages.
A binding can be missing even when a source-level interaction remains possible.

| Case | Intent | Naive Union | Witness only | ECAC | ECAC with proofs |
| --- | --- | --- | --- | --- | --- |
| AS-M07 | DECLARED | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN |
| AS-M07 | POTENTIAL | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN |
| AS-M07 | OBSERVED | VIOLATED → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN |
| AS-M07 | STRUCTURAL | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN |
| AS-M07 | Bounded | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → VIOLATED |
| ES-M06 | DECLARED | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN |
| ES-M06 | POTENTIAL | SATISFIED → SATISFIED | SATISFIED → SATISFIED | SATISFIED → SATISFIED | SATISFIED → SATISFIED |
| ES-M06 | OBSERVED | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN |
| ES-M06 | STRUCTURAL | SATISFIED → SATISFIED | SATISFIED → SATISFIED | SATISFIED → SATISFIED | SATISFIED → SATISFIED |
| ES-M06 | Bounded | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → VIOLATED |
| TS-M06 | DECLARED | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN |
| TS-M06 | POTENTIAL | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN |
| TS-M06 | OBSERVED | VIOLATED → VIOLATED | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN | UNKNOWN → UNKNOWN |
| TS-M06 | STRUCTURAL | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN |
| TS-M06 | Bounded | SATISFIED → VIOLATED | SATISFIED → UNKNOWN | SATISFIED → UNKNOWN | SATISFIED → VIOLATED |

* **AS-M07** frontend loses its ad address import and startup dependency. The gateway code also changes. [AS-C007 proof](completeness-certificates.jsonl) `e9f734d357199f5aa9937ec26d4c578f1e84759c41a24980c7c20befd342b23f`
* **ES-M06** webhooksClient loses its explicit webHooksApi reference. The source client registration remains. [ES-C006 proof](completeness-certificates.jsonl) `d4f63a31a1448448a552897ba3658b09c80b49019394d386148da77e1f3b0436`
* **TS-M06** image loses the explicit registry binding. A process default is outside this query. [TS-C006 proof](completeness-certificates.jsonl) `25f6a906507bfd5bcd6073cd9553167cd9cafc4e9673820f16f1a9c5c40bc206`

See the [role pairs](removal-analysis.csv), [support map](removal-witnesses.json) and
[patch review](../../../cases/jss/phase6-v1/declaration-review.yaml).
The ordinary union can assume absence. Only a matched certificate can close a required
slot for ECAC. Removing the proof leaves the original incomplete decision. Neither
a removed registration nor a negative trace observation establishes runtime removal.
