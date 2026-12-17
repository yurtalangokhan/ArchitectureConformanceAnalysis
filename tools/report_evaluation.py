"""Render manuscript tables and the README excerpt from the published ledgers."""

import csv
import json
from pathlib import Path

from archdrift.experiments.ecac import METHODS
from archdrift.experiments.evaluation import DESIGN, EXPANDED, FULL

type Record = dict[str, str]


def read(out: Path, name: str) -> list[Record]:
    with (out / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def select(rows: list[Record], **fields: str) -> list[Record]:
    return [r for r in rows if all(r[k] == v for k, v in fields.items())]


def one(rows: list[Record], **fields: str) -> Record:
    (item,) = select(rows, **fields)
    return item


def write(path: Path, content: str) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content.rstrip() + "\n")


def percent(value: str) -> str:
    return f"{float(value) * 100:.1f}%" if value else "-"


def scores(r: Record, prefix: str) -> str:
    return "/".join(
        f"{float(x):.3f}" if x else "-"
        for k in ("precision", "recall", "f1")
        for x in [r[f"{prefix}_{k}"]]
    )


def counts(r: Record, prefix: str) -> str:
    return "/".join(r[f"{prefix}_{k}"] for k in ("tp", "fp", "fn"))


def band(r: Record, key: str) -> str:
    return f"{r[key + '_median']} [{r[key + '_min']}, {r[key + '_max']}]"


def points(r: Record, name: str = "difference") -> str:
    point = float(r["risk_difference" if name == "difference" else name]) * 100
    lo, hi = (float(r[name + "_" + k]) * 100 for k in ("lo", "hi"))
    return f"{point:.1f} [{lo:.1f}, {hi:.1f}]"


def label(r: Record) -> str:
    return "Full" if r["view"] == FULL else "+".join(v[0] for v in r["view"].split("+"))


def markdown(rows: list[list[str]]) -> str:
    lines = [rows[0], ["---"] * len(rows[0]), *rows[1:]]
    return "\n".join("| " + " | ".join(r) + " |" for r in lines)


def publish(out: Path, name: str, caption: str, rows: list[list[str]]) -> str:
    """Keep compact CSV, Markdown and LaTeX aligned cell for cell."""
    with (out / "tables" / f"{name}.csv").open("x", encoding="utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    with (out / "tables.tex").open("a", encoding="utf-8", newline="\n") as stream:

        def line(value: str) -> None:
            stream.write(value + "\n")

        if stream.tell():
            line("")
        line(r"\begin{table*}[htbp]\centering\footnotesize")
        line(r"\caption{" + caption + r"}\label{tab:study-" + name + "}")
        line(
            r"\setlength{\tabcolsep}{3pt}\begin{tabular}{ll" + "r" * (len(rows[0]) - 2) + r"}\hline"
        )
        for i, cells in enumerate(rows):
            line(" & ".join(cells).replace("%", r"\%").replace("_", r"\_") + r" \\")
            if not i:
                line(r"\hline")
        line(r"\hline\end{tabular}\end{table*}")
    return markdown(rows)


def performance(out: Path) -> None:
    trials = read(out, "performance")
    summary = read(out, "performance-summary")
    env = json.loads((out / "environment.json").read_bytes())
    rows = [["Method", "Measure", "Median", "MAD", "Minimum", "Maximum"]]
    for r in summary:
        scale = 1024**2 if r["metric"] == "peak_rss_bytes" else 1
        metric = "peak RSS MiB" if scale > 1 else r["metric"].replace("_", " ")
        rows.append(
            [
                r["method"],
                metric,
                *[f"{float(r[k]) / scale:.2f}" for k in ("median", "mad", "minimum", "maximum")],
            ]
        )
    vol = trials[0]
    links = [
        ["Method", "Graphs", "Nodes", "Edges", "Located edges", "Checks", "Located / definitive"]
    ]
    for m in METHODS:
        trial = select(trials, method=m)[0]
        links.append(
            [
                m,
                *[trial[k] for k in ("graphs", "nodes", "edges", "located_edges", "checks")],
                f"{trial['located_decisions']}/{trial['definitive']}",
            ]
        )
    write(
        out / "performance.md",
        f"""# Offline performance | paired evaluation v1

[Environment](environment.json) · [Trials](performance.csv) · [Summaries](performance-summary.csv)

{env["processor"]} · {env["logical_cpus"]} logical CPUs · {env["os"]} · Python {env["python"]}

Each method ran {summary[0]["trials"]} times in fresh processes on the same host, alternating order.
MAD is median absolute deviation. Wall times use milliseconds for the entire primary corpus,
including both roles. Replay sums reconstruction and decisions. Peak RSS covers process lifetime.

{markdown(rows)}

Both methods processed {int(vol["logical_bytes"]):,} logical input bytes per trial across
{vol["unique_paths"]} distinct paths ({int(vol["distinct_path_bytes"]):,} bytes), with
{int(vol["observations"]):,} candidates and {int(vol["support_records"]):,} support links.
Totals count shared baselines per use. Located edges require a locator on at least one witness.
Located decisions require all supporting fingerprints to resolve to located evidence.

{markdown(links)}

Reconstruction dominates measured replay. Repetition ranges describe this host under uncontrolled
cache and load conditions. The decision timer excludes evidence loading, scoring and reporting.
See the [protocol](../../../cases/study/evaluation-v1/method.md#efficiency-and-reproducibility).
[Acquisition elapsed times](acquisition-attempts.csv) include queue time and failed attempts.
The historical cohort lacks a comparable end-to-end acquisition benchmark.
""",
    )


def render(root: Path, out: Path) -> str:
    (out / "tables").mkdir()
    metrics = read(out, "metrics")
    overall = select(metrics, scope="all", profile=EXPANDED)
    full = select(metrics, view=FULL, profile=EXPANDED)
    first, last = [one(full, method=m, scope="all") for m in METHODS]
    n = last["available"]
    checks = last["total"]
    pos = last["expected_violations"]
    neg = last["expected_satisfactions"]
    headline = (
        f"The two methods detected **{last['detected']}/{n} mutations "
        f"({percent(last['detection_rate'])})** with all evidence families. "
        f"Naive Union and ECAC respectively returned incorrect satisfaction on "
        f"{first['incorrect_satisfactions']}/{pos} and {last['incorrect_satisfactions']}/{pos} "
        f"expected violations. Decision coverage was {first['definitive']}/{checks} "
        f"({percent(first['decision_coverage'])}) and {last['definitive']}/{checks} "
        f"({percent(last['decision_coverage'])})."
    )
    inventory = read(out, "evidence-inventory")
    log = read(out, "acquisition-attempts")
    valid = select(log, valid="True")
    runs = select(valid, role="mutant")
    by_view = publish(
        out,
        "views",
        "Expanded profile. Paired detections and mutant agreement.",
        [
            ["View", "Method", "Paired", "Rate", "Reference", "Edit P/R/F1", "Contract P/R/F1"],
            *[
                [
                    label(r),
                    r["method"],
                    r["detected"] + "/" + n,
                    percent(r["detection_rate"]),
                    r["reference_matches"] + "/" + n,
                    scores(r, "structural"),
                    scores(r, "contract"),
                ]
                for r in overall
            ],
        ],
    )
    decisions = publish(
        out,
        "decisions",
        "Mutant decisions against the controlled labels.",
        [
            ["View", "Method", "Definite", "Unknown", "False SAT", "False VIOL", "Located"],
            *[
                [
                    label(r),
                    r["method"],
                    r["definitive"] + "/" + checks,
                    percent(r["unknown_rate"]),
                    r["incorrect_satisfactions"]
                    + "/"
                    + pos
                    + " ("
                    + percent(r["incorrect_satisfaction_rate"])
                    + ")",
                    r["false_positive"]
                    + "/"
                    + neg
                    + " ("
                    + percent(r["incorrect_violation_rate"])
                    + ")",
                    r["traceable_decisions"] + "/" + r["definitive"],
                ]
                for r in overall
            ],
        ],
    )
    systems = publish(
        out,
        "systems",
        "Full profile by system.",
        [
            [
                "System",
                "Method",
                "Paired",
                "Confirmed",
                "Edit P/R/F1",
                "Contract P/R/F1",
                "Definite",
            ],
            *[
                [
                    r["group"],
                    r["method"],
                    r["detected"] + "/" + r["available"],
                    r["confirmed_declarations"],
                    scores(r, "structural"),
                    scores(r, "contract"),
                    r["definitive"] + "/" + r["total"],
                ]
                for r in select(full, scope="system")
            ],
        ],
    )
    kinds = [["Type", "Method", "Paired", "TP/FP/FN", "Contract P/R/F1", "Definite"]]
    for r in select(full, scope="contract_type"):
        target = one(full, method=r["method"], scope="target_type", group=r["group"])
        kinds.append(
            [
                r["group"].replace("_", " ").title(),
                r["method"],
                target["detected"] + "/" + target["available"],
                "/".join(r[k] for k in ("true_positive", "false_positive", "false_negative")),
                scores(r, "contract"),
                r["definitive"] + "/" + r["total"],
            ]
        )
    types = publish(
        out, "types", "Full profile by targeted mutation and actual contract type.", kinds
    )
    profiles = select(metrics, scope="cohort", view=FULL)
    cohorts = publish(
        out,
        "profiles",
        "Full view by cohort and acquisition profile.",
        [
            ["Cohort", "Profile", "Method", "Paired", "Unavailable", "Definite", "Contract P/R/F1"],
            *[
                [
                    r["group"],
                    r["profile"],
                    r["method"],
                    r["detected"] + "/" + r["available"],
                    r["unavailable_count"],
                    r["definitive"] + "/" + r["total"],
                    scores(r, "contract"),
                ]
                for r in profiles
            ],
        ],
    )
    paired = read(out, "paired-comparisons")
    main = one(paired, contrast="method", profile=EXPANDED, view=FULL)
    matched = one(paired, contrast="profile", method="ECAC", view=FULL)
    contrast = [main, *select(paired, contrast="view", method="ECAC")]
    effects = publish(
        out,
        "effects",
        "Paired detection effects and exploratory sign flips.",
        [
            [
                "Left",
                "Right",
                "Both",
                "Left only",
                "Right only",
                "Neither",
                "Effect [interval]",
                "Flip p",
            ],
            *[
                [
                    r["left"] if r == main else label(r),
                    "ECAC" if r == main else "Full",
                    r["both"],
                    r["left_only"],
                    r["right_only"],
                    r["neither"],
                    points(r),
                    r["exact_system_flip_p"],
                ]
                for r in contrast
            ],
        ],
    )
    decision_effects = publish(
        out,
        "decision-effects",
        "Full view. ECAC minus Naive Union.",
        [
            ["Measure", "Naive Union", "ECAC", "Difference in points [interval]"],
            *[
                [
                    k.replace("_", " ").title(),
                    percent(first[k]),
                    percent(last[k]),
                    points(main, k + "_difference"),
                ]
                for k in (
                    "decision_coverage",
                    "incorrect_satisfaction_rate",
                    "incorrect_violation_rate",
                    "contract_recall",
                )
            ],
        ],
    )
    singles = select(read(out, "complementarity"), method="ECAC", profile=EXPANDED)
    losses = ", ".join(one(singles, view=v)["lost_if_family_removed"] for v in FULL.split("+"))
    sensitivity = read(out, "robustness-summary")
    retention = publish(
        out,
        "retention",
        "Whole-trace retention. Medians and seed ranges.",
        [
            [
                "View",
                "Method",
                "Kept",
                "Hits",
                "False SAT",
                "Unknown",
                "Edit recall",
                "Contract recall",
            ],
            *[
                [
                    label(r),
                    r["method"],
                    r["retention"] + "%",
                    band(r, "detected"),
                    band(r, "incorrect_satisfactions"),
                    percent(r["unknown_rate_median"]),
                    percent(r["structural_recall_median"]),
                    percent(r["contract_recall_median"]),
                ]
                for r in sensitivity
                if r["view"] in ("Runtime", FULL)
            ],
        ],
    )
    trials = read(out, "performance")
    workloads = read(out, "workload-runs")
    run_table = [["Mutation", "Profile", "Runtime", "Full"]]
    for mid, condition in sorted({(r["mutation"], r["condition"]) for r in workloads}):
        values = [mid, condition]
        for view in ("Runtime", FULL):
            current = select(workloads, mutation=mid, condition=condition, view=view)
            a, b = [[r["detected"] for r in select(current, method=m)] for m in METHODS]
            if a != b:
                raise ValueError("Report separately by method for discordant repeats")
            values.append(f"{a.count('True')}/{len(a)}")
        run_table.append(values)
    workload = publish(out, "runs", "Separate repeated and varied workload executions.", run_table)
    template = (root / DESIGN / "report-template.md").read_text(encoding="utf-8")
    write(
        out / "report.md",
        template.format(
            headline=headline,
            n=n,
            checks=checks,
            positives=pos,
            negatives=neg,
            roles=len(inventory),
            captures=len({r["runtime_sha256"] for r in inventory}),
            baselines=len({r["baseline_sha256"] for r in inventory}),
            attempts=len(log),
            invalid=len(log) - len(valid),
            base_runs=len(valid) - len(runs),
            new_runs=len(select(runs, run="1")),
            repeats=len(runs) - len(select(runs, run="1")),
            edits=int(last["structural_tp"]) + int(last["structural_fn"]),
            views=by_view,
            paired_counts=counts(last, "structural"),
            ref_counts=counts(last, "reference"),
            decisions=decisions,
            systems=systems,
            types=types,
            hits=last["detected"],
            confirmed=last["confirmed_declarations"],
            uncertain=last["unconfirmed_hits"],
            cohorts=cohorts,
            matched=matched["matched"],
            original_hits=matched["left_hits"],
            expanded_hits=matched["right_hits"],
            losses=losses,
            synergy=singles[0]["full_without_singleton"],
            effects=effects,
            assignments=main["assignments"],
            decision_effects=decision_effects,
            rate_interval=f"[{percent(main['right_lo'])}, {percent(main['right_hi'])}]",
            retention=retention,
            seeds=max(int(r["conditions"]) for r in sensitivity),
            runs=workload,
            trials=len(trials),
        ),
    )
    performance(out)
    return f"""<!-- evaluation:start -->
## Paired structural evaluation

The [empirical package](results/study/evaluation-v1/report.md) evaluates the
[master suite](cases/study/evaluation-v1/master-suite.yaml) using paired baselines and mutants.
{headline}

See the [trace sensitivity results](results/study/evaluation-v1/robustness-summary.csv),
[performance measurements](results/study/evaluation-v1/performance.md) and
[protocol and limitations](cases/study/evaluation-v1/method.md).
Verify the frozen release from the repository root or generate a fresh benchmark in a new directory.

```powershell
.\\.venv\\Scripts\\python.exe tools/run_evaluation.py --verify
.\\.venv\\Scripts\\python.exe tools/run_evaluation.py --output workspaces/evaluation-reproduction
```
<!-- evaluation:end -->"""
