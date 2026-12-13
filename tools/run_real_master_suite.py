from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from archdrift.experiments import ExperimentSuiteResult, run_suite, write_suite_reports

SYSTEMS = {
    "astronomy-shop": ("astronomy-suite.yaml", "AS", 6),
    "eshop": ("eshop-suite.yaml", "ES", 5),
    "teastore": ("teastore-suite.yaml", "TS", 5),
}


def paper_results(result: ExperimentSuiteResult) -> str:
    def detected(value: bool) -> str:
        return "Yes" if value else "No"

    non_runtime = {
        case.mutation_id for case in result.cases
        if case.result.non_runtime_detected_expected_violation
    }
    runtime = {
        case.mutation_id for case in result.cases
        if case.result.runtime_detected_expected_violation
    }
    fused = {
        case.mutation_id for case in result.cases if case.result.fused_detected_expected_violation
    }
    expected = {case.mutation_id for case in result.cases}
    lines = [
        "# ICSA 2027 Results and Discussion",
        "",
        "## Results",
        "",
        f"We evaluated {len(expected)} controlled mutations across Astronomy Shop, eShop, and "
        "TeaStore using frozen deployment, source-static, and runtime evidence. A case counts as "
        "fully detected when the evaluator reports every contract violation specified by its "
        "mutation oracle. Contract and structural counts are micro-aggregated across cases.",
        "",
        "| Evidence | Detected | Rate | Contract TP | FP | FN | Precision | Recall | F1 | "
        "Evaluability |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def rate(value: float | None) -> str:
        return f"{value:.3f}" if value is not None else "N/A"

    overall = (
        ("Non-Runtime", result.overall.non_runtime),
        ("Runtime", result.overall.runtime),
        ("Fused", result.overall.fused),
    )
    for label, aggregate in overall:
        metrics = aggregate.contract_violations
        lines.append(
            f"| {label} | {aggregate.fully_detected_case_count}/{aggregate.case_count} | "
            f"{aggregate.fully_detected_case_count / aggregate.case_count:.2%} | "
            f"{metrics.true_positive} | "
            f"{metrics.false_positive} | {metrics.false_negative} | {rate(metrics.precision)} | "
            f"{rate(metrics.recall)} | {rate(metrics.f1)} | {rate(metrics.evaluability_rate)} |"
        )

    lines.extend([
        "",
        "| Evidence | Structural TP | FP | FN | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for label, aggregate in overall:
        structural = aggregate.structural
        lines.append(
            f"| {label} | {structural.true_positive} | {structural.false_positive} | "
            f"{structural.false_negative} | {rate(structural.precision)} | "
            f"{rate(structural.recall)} | {rate(structural.f1)} |"
        )

    lines.extend([
        "",
        "| System | Non-Runtime | Runtime | Fused |",
        "|---|---:|---:|---:|",
    ])
    labels = {"astronomy-shop": "Astronomy Shop", "eshop": "eShop", "teastore": "TeaStore"}
    for scope in result.systems:
        counts = " | ".join(
            f"{view.fully_detected_case_count}/{scope.case_count}"
            for view in (scope.non_runtime, scope.runtime, scope.fused)
        )
        lines.append(f"| {labels[scope.scope_id]} | {counts} |")

    lines.extend([
        "",
        "| Mutation | Non-Runtime | Runtime | Fused |",
        "|---|---:|---:|---:|",
    ])
    for case in result.cases:
        mutation = case.mutation_id
        outcomes = " | ".join(detected(mutation in view) for view in (non_runtime, runtime, fused))
        lines.append(f"| {mutation} | {outcomes} |")

    def names(values: set[str]) -> str:
        return ", ".join(sorted(values)) or "none"

    lines.extend([
        "",
        "The full per-system aggregates and per-case measurements are available in the "
        "[suite report](suite-report.md), [CSV](suite-summary.csv), and "
        "[result JSON](suite-result.json). The [suite manifest](suite-manifest.json) records "
        "the evaluator inputs and fingerprints.",
        "",
        "## Discussion",
        "",
        f"Fusion detected {len(fused - non_runtime)} additional mutations relative to "
        f"Non-Runtime ({names(fused - non_runtime)}) and {len(fused - runtime)} relative "
        f"to Runtime ({names(fused - runtime)}). The two input views both detected "
        f"{names(non_runtime & runtime)}. The Fused detections equal the union of the input "
        f"views in this suite. The missed cases were {names(expected - fused)}.",
        "",
        "The three M02 mutations were visible through configuration. Deployment evidence "
        "supported AS-M02 and TS-M02, and the eShop AppHost model supported ES-M02. "
        "For the M03 cases, deployment and source-code evidence both supported AS-M03, "
        "the AppHost model supported ES-M03, and deployment evidence supported TS-M03. "
        "Captured interactions supplied the seven Runtime-only detections. These "
        "comparisons measure the combined Non-Runtime view. The contribution of source-static "
        "analysis can be described from evidence support, and an independent detection rate "
        "for that channel would require a separate evaluation.",
        "",
        "The three M04 mutations were deliberately gated. AS-M04 added a cart-to-recommendation "
        "gRPC call behind a request header. ES-M04 added a payment-processor-to-identity HTTP "
        "call behind an environment flag in the stock-confirmation handler. TS-M04 added an "
        "image-to-recommender HTTP call behind an environment flag. The recorded workloads "
        "left these gates inactive, and the frozen Non-Runtime views contained none of the "
        "three target edges. Fusion uses the available observations, so all three edges "
        "remained undetected.",
        "",
        "The two extra contract violations in both Runtime and Fused occurred in Astronomy "
        "Shop. AS-C001 flagged checkout-to-recommendation gRPC evidence in AS-M02 and AS-M03, "
        "whose mutation oracles specify other contracts. The corresponding AS-M02 baseline "
        "trace already contains that interaction. These entries count as false positives "
        "against the case-level mutation oracles. The trace evidence supports the observed "
        "interaction, and its occurrence in the AS-M02 baseline limits attribution to that "
        "mutation.",
        "",
        "Runtime made 65 of 86 contract evaluations possible. Its 21 unavailable evaluations "
        "comprised one expected positive and 20 expected negatives. AS-C004 in AS-M04 was "
        "the unavailable positive because the Runtime view lacked the recommendation node. "
        "Fusion restored evaluability to 86 of 86 by supplying missing nodes and evidence. "
        "The three gated mutations remained undetected after that increase in evaluability. "
        "The unavailable positive is already included in the Runtime false-negative count.",
        "",
        "Fused had the highest contract F1 and structural recall. Runtime had the highest "
        "structural precision and F1. Structural false positives are reconstructed relations "
        "outside the oracle's target delta relative to the reference graph. This count includes "
        "legitimate interactions omitted by the reference graph as well as any spurious edges. "
        "The contract and structural numbers therefore answer different questions.",
        "",
        "The rates describe these 16 controlled changes under the selected releases, workloads, "
        "instrumentation, evidence profiles, and contracts. Several cases share a verified "
        "baseline capture, and inferences about general detection rates require more systems, "
        "workloads, and independently repeated runs. The intentionally inactive gates "
        "characterize coverage limits for these evidence profiles.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the complete empirical master suite.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--paper", action="store_true", help="Write the ICSA Results and Discussion package.",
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
    result_path = output / "suite-result.json"
    report_names = (
        "suite-result.json", "suite-manifest.json", "suite-summary.csv", "suite-report.md",
    )
    if not args.paper or not all((output / name).is_file() for name in report_names):
        print(write_suite_reports(result=result, output_dir=output))
    if args.paper:
        stored = json.loads(result_path.read_bytes())
        replay = result.model_copy(update={"git_commit": stored["git_commit"]})
        if replay.model_dump(mode="json") != stored:
            raise ValueError("Master suite report has changed. Regenerate the suite reports first.")
        (output / "icsa-2027-results-discussion.md").write_text(
            paper_results(result), encoding="utf-8",
        )


if __name__ == "__main__":
    main()
