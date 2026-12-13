from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from archdrift.experiments import ExperimentSuiteResult, run_suite, write_suite_reports

SYSTEMS = {
    "astronomy-shop": ("astronomy-suite.yaml", "AS", 6),
    "eshop": ("eshop-suite.yaml", "ES", 5),
    "teastore": ("teastore-suite.yaml", "TS", 5),
}


def paper_results(result: ExperimentSuiteResult) -> str:
    detection: dict[str, set[str]] = {"non-runtime": set(), "runtime": set(), "fused": set()}
    for case in result.cases:
        for channel, detected in zip(detection, (
            case.result.non_runtime_detected_expected_violation,
            case.result.runtime_detected_expected_violation,
            case.result.fused_detected_expected_violation,
        ), strict=True):
            if detected:
                detection[channel].add(case.mutation_id)

    non_runtime, runtime, fused = detection.values()
    expected = {case.mutation_id for case in result.cases}
    lines = [
        "# ICSA 2027 Results and Discussion",
        "",
        "## Results",
        "",
        f"We evaluated {len(expected)} controlled mutations across Astronomy Shop, eShop, and "
        "TeaStore using frozen deployment, source-static, and runtime evidence.",
        "",
        "| Evidence | Detected | Rate | Contract TP | FP | FN | Precision | Recall | F1 | "
        "Evaluability |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def rate(value: float | None) -> str:
        return f"{value:.3f}" if value is not None else "N/A"

    for label, aggregate in (
        ("Non-Runtime", result.overall.non_runtime),
        ("Runtime", result.overall.runtime),
        ("Fused", result.overall.fused),
    ):
        metrics = aggregate.contract_violations
        lines.append(
            f"| {label} | {aggregate.fully_detected_case_count} | "
            f"{rate(aggregate.full_detection_rate)} | {metrics.true_positive} | "
            f"{metrics.false_positive} | {metrics.false_negative} | {rate(metrics.precision)} | "
            f"{rate(metrics.recall)} | {rate(metrics.f1)} | {rate(metrics.evaluability_rate)} |"
        )

    def names(values: set[str]) -> str:
        return ", ".join(sorted(values)) or "none"

    lines.extend([
        "",
        "The [suite report](suite-report.md) provides per-system results, per-mutation detection, "
        "and structural detection metrics.",
        "",
        "## Discussion",
        "",
        f"Fusion detected {len(fused - non_runtime)} mutations beyond Non-Runtime "
        f"({names(fused - non_runtime)}) and {len(fused - runtime)} beyond Runtime "
        f"({names(fused - runtime)}). The independent channels overlapped on "
        f"{len(non_runtime & runtime)} cases.",
        "",
        f"Only Non-Runtime detected {names(non_runtime - runtime)}. Only Runtime detected "
        f"{names(runtime - non_runtime)}. The missed mutations were {names(expected - fused)}.",
        "",
        "Deployment and source-static evidence make modeled dependencies visible independently "
        "of workload execution. Runtime evidence covers instrumented interactions exercised "
        "by the selected workloads. The jointly missed cases delimit the coverage of these "
        "specific evidence profiles and workloads.",
        "",
        "The controlled mutations and pinned subject revisions support comparison under "
        "these workloads. Detection rates describe the selected mutations and deployments.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the complete empirical master suite.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--paper", action="store_true", help="Also write the ICSA Results and Discussion draft.",
    )
    args = parser.parse_args()
    root = args.project_root.resolve()
    case_paths = []
    for system, (filename, prefix, count) in SYSTEMS.items():
        source = yaml.safe_load((root / "cases" / "real" / filename).read_bytes())
        expected = [
            f"cases/real/{system}/{prefix}-M{index:02}.yaml" for index in range(1, count + 1)
        ]
        if set(source["cases"]) != set(expected) or len(source["cases"]) != count:
            raise ValueError(f"Unexpected empirical case set for {system}.")
        for path in expected:
            if not (root / path).is_file():
                raise FileNotFoundError(root / path)
        case_paths.extend(expected)

    suite_file = Path("cases/real/master-suite.yaml")
    document = {"schema_version": "1.0", "suite_id": "architecture-drift-real-master",
                "cases": case_paths}
    suite_path = root / suite_file
    content = yaml.safe_dump(document, sort_keys=False).encode("utf-8")
    if suite_path.exists():
        if suite_path.read_bytes() != content:
            raise ValueError("Frozen master suite definition differs.")
    else:
        with suite_path.open("xb") as stream:
            stream.write(content)
    result = run_suite(project_root=root, suite_file=suite_file)
    output = root / "results" / "real-experiments" / "master"
    print(write_suite_reports(result=result, output_dir=output))
    if args.paper:
        (output / "icsa-2027-results-discussion.md").write_text(
            paper_results(result), encoding="utf-8",
        )


if __name__ == "__main__":
    main()
