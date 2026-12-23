# Offline performance | paired evaluation v1

[Environment](environment.json) · [Trials](performance.csv) · [Summaries](performance-summary.csv)

Intel64 Family 6 Model 158 Stepping 10, GenuineIntel · 12 logical CPUs · Windows-10-10.0.19045-SP0 · Python 3.12.10

Each method ran 3 times in fresh processes on the same host, alternating order.
MAD is median absolute deviation. Wall times use milliseconds for the entire primary corpus,
including both roles. Replay sums reconstruction and decisions. Peak RSS covers process lifetime.

| Method | Measure | Median | MAD | Minimum | Maximum |
| --- | --- | --- | --- | --- | --- |
| Naive Union | reconstruction ms | 6050.37 | 606.49 | 5391.21 | 6656.85 |
| Naive Union | decision ms | 16.11 | 0.11 | 16.01 | 21.10 |
| Naive Union | replay ms | 6066.48 | 611.48 | 5407.22 | 6677.96 |
| Naive Union | peak RSS MiB | 90.67 | 0.03 | 90.63 | 90.70 |
| ECAC | reconstruction ms | 5321.47 | 197.19 | 5124.28 | 6448.95 |
| ECAC | decision ms | 38.83 | 0.30 | 38.53 | 46.37 |
| ECAC | replay ms | 5360.30 | 197.49 | 5162.81 | 6495.32 |
| ECAC | peak RSS MiB | 90.92 | 0.46 | 90.46 | 92.23 |

Both methods processed 150,587,297 logical input bytes per trial across
113 distinct paths (121,254,232 bytes), with
4,482 candidates and 66,451 support links.
Totals count shared baselines per use. Located edges require a locator on at least one witness.
Located decisions require all supporting fingerprints to resolve to located evidence.

| Method | Graphs | Nodes | Edges | Located edges | Checks | Located / definitive |
| --- | --- | --- | --- | --- | --- | --- |
| Naive Union | 66 | 924 | 1838 | 1838 | 346 | 52/314 |
| ECAC | 66 | 924 | 1838 | 1838 | 346 | 52/52 |

Reconstruction dominates measured replay. Repetition ranges describe this host under uncontrolled
cache and load conditions. The decision timer excludes evidence loading, scoring and reporting.
See the [protocol](../../../cases/study/evaluation-v1/method.md#efficiency-and-reproducibility).
[Acquisition elapsed times](acquisition-attempts.csv) include queue time and failed attempts.
The historical cohort lacks a comparable end-to-end acquisition benchmark.
