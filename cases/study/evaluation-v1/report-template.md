# ArchitectureDrift | Empirical evaluation

**Paired evaluation v1** · [Master suite](../../../cases/study/evaluation-v1/master-suite.yaml) · [Protocol](../../../cases/study/evaluation-v1/protocol.yaml) · [Definitions and assumptions](../../../cases/study/evaluation-v1/method.md) · [LaTeX tables](tables.tex) · [CSV tables](tables/)

{headline}

## Study population and audit

The [catalog](mutation-catalog.csv) identifies pins, patches, oracles, contract documents and references. The [review ledger](ground-truth-review.csv) separates design checks from execution evidence. The [inventory](evidence-inventory.csv) covers {roles} primary role records backed by {captures} distinct OTLP file contents. There are {baselines} distinct baseline contents. Shared captures receive identical trace masks.

The [attempt ledger](acquisition-attempts.csv) covers the prior extension campaigns. Of {attempts} attempts, {invalid} were invalid and retain exclusion reasons. The valid records comprise {base_runs} baselines, {new_runs} primary mutants and {repeats} extra executions. The [operations record](acquisition-notes.json) retains retries, processing issues and control limitations. The earlier cohort entered by frozen replay only. Historical execution checks of uneven strength are flagged in the inventory. Blank checks are unavailable. [Original pooled results](../../real-experiments/master/) remain separate.

## RQ1 · Agreement with controlled labels

The primary profile uses expanded source analysis. Both methods use the same admissible evidence, graph and structural contract intent per role. The endpoint requires every expected edit and every targeted violation newly observed relative to that mutation's own baseline. The reference column counts mutants meeting all target verdicts irrespective of baseline. P/R/F1 use micro counts. S, D and R denote source, deployment and runtime. A dash indicates an undefined ratio.

{views}

There are {edits} expected edits. Comparing the observed mutant with the partial design reference gives {ref_counts} TP/FP/FN. Comparing with its observed baseline gives {paired_counts}. Many reference discrepancies predate the intervention. The unexpected paired additions remain in the scores. ES-M05 newly exposes event-bus publication that [the reference review](../../../cases/study/reference-review.yaml) traces to existing code. TS-M07 and TS-M08 expose calls to `db`, distinct from the modeled database relation. These observations do not establish introductions.

{decisions}

The {checks} mutant checks include {positives} model positives and {negatives} model negatives. False SAT uses all positives and false VIOL uses all negatives. UNKNOWN on a positive counts against recall. Provenance divides definitive decisions with located supporting evidence by all definitive decisions. Read error rates alongside coverage. ECAC leaves more checks unresolved and has lower contract recall. Its remaining incorrect satisfaction is ES-M06. Source evidence still supports the webhook client while the AppHost binding is removed. The declaration-specific verdict is UNKNOWN. Both ECAC false violations are AS-C001, already observed at baseline in AS-M02 and AS-M03.

### Full view by system and contract type

{systems}

{types}

Type rows score the actual checks of that type. The paired column instead uses mutations targeting that type. Multi-target cases occur in multiple such denominators. [All metrics](metrics.csv) include raw confusion counts, paired contract transitions and separate system, cohort, target and check partitions for each method, view and profile. The [decisions](contract-decisions.csv) link baseline and mutant reasons to [support records](witnesses.json) by fingerprint.

## RQ2 · Attribution, complementarity and paired effects

Of the {hits} full-view detections, {confirmed} have confirmed new declarations within the matched descriptor scope. The remaining {uncertain} have uncertain introduction. This is an observation-based endpoint. For example, TS-M10 has runtime evidence while the potential-interaction target remains UNKNOWN for ECAC. The [per-mutation table](per-mutation.csv) preserves these intent diagnostics, persistent violations and observed losses. AS-M07, ES-M06 and TS-M06 are all missed removals. Naive Union flags the first and last against the reference, but absence alone cannot establish removal.

{cohorts}

Original and expanded historical rows overlap. The original source-dependent views lack historical TeaStore inputs. On the {matched} common full-view cases the original and expanded profiles recover {original_hits} and {expanded_hits} mutations respectively. See [every view including unavailable cells](ablations.csv). No extension is assigned an original acquisition.

Dropping source, deployment or runtime from the full view loses {losses} detections respectively. There are {synergy} full hits missed by every single family. The [matched ID sets](complementarity.csv) show overlap and reversals. Source-level target resolution may itself use deployment bindings. These differences describe evidence projections, without isolating causal effects.

{effects}

Effects are right minus left in percentage points. The method contrast compares ECAC with Naive Union. Each view contrast compares full with the listed view under ECAC. The methods have the same paired hit sets in the expanded views. The two-sided system flip calculation enumerates {assignments} sign assignments under hypothetical independent, symmetric system effects. Dependence within systems precludes ordinary independent-pair McNemar inference here.

{decision_effects}

The full-view detection rate has a descriptive system bootstrap interval of {rate_interval}. Brackets give empirical 2.5th and 97.5th percentiles from ordered resamples of entire systems. With only three systems these ranges can be degenerate and cannot justify population or significance claims. [Paired data](paired-comparisons.csv) include exact discordant IDs, effect sizes, exclusions, leave-one-system-out sensitivity and original-profile contrasts. Related interventions across systems further weaken independence.

## RQ3 · Partial runtime evidence

{retention}

Rows show medians across {seeds} fixed trace rankings at reduced levels and one unmodified result at 100%. Brackets show observed seed ranges for counts. The denominator stays at {n} paired mutations per condition. False SAT counts use {positives} positives. Unknown rates use {checks} decisions. Structural and contract recall use {edits} edits and {positives} positive checks respectively. The [seed results](robustness.csv) retain lost and gained IDs. [All four runtime views](robustness-summary.csv) and [individual outcomes](robustness-pairs.csv) use [selection vectors](derived/trace-masks.jsonl) with [realized trace and span counts](derived/trace-retention.csv). Views without runtime evidence remain fixed. Trace deletion is an offline sensitivity analysis. It cannot simulate live sampling or workload changes.

### Independently recorded repetitions

{runs}

Each cell reports paired detections over executions for a single condition. Both methods agree here. The [run ledger](workload-runs.csv) includes the primary and each repeat, with the actual baseline digest. TeaStore's extra product request in the third run had its own baseline and retained the TS-M10 result. One changed workload for one mutation does not establish invariance. Repeats never enter the primary denominator.

## RQ4 · Efficiency and provenance

The [benchmark report](performance.md) gives measured wall time, peak resident memory, variability and evidence volume. All {trials} isolated evaluations reproduce the corresponding full-view graph, support and verdict digest across both roles. Frozen acquisition durations include queue delays and are excluded from replay. Graph witnesses locate evidence without certifying completeness.

## Threats and reproduction

Legacy mutation design, reused baselines, partial instrumentation, bounded static extraction and synthetic labels limit interpretation. The original workloads do not exercise every target. Source roots, aliases and unresolved bindings constrain detection. There is no real-world longitudinal validation. See [assumptions and threats](../../../cases/study/evaluation-v1/method.md#threats-to-validity), the [manifest](manifest.json) and the [frozen input hashes](input-hashes.json).

From the repository root with the project environment installed, verify archived measurements by hash and independently replay all substantive tables. To remeasure, choose a fresh output directory.

```powershell
.\.venv\Scripts\python.exe tools/run_evaluation.py --verify
.\.venv\Scripts\python.exe tools/run_evaluation.py --output workspaces/evaluation-reproduction
```
