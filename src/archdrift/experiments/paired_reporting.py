"""Versioned offline reports. The historical summary is read only for comparison."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, TypeAdapter

from archdrift.analysis.conformance import evaluate_contract_document
from archdrift.analysis.coverage import evaluate_baseline_coverage
from archdrift.analysis.fusion import EvidenceGraphViews, ReconstructionResult
from archdrift.analysis.metrics import SetDetectionMetrics, combine_detection_metrics
from archdrift.analysis.paired import Attribution, PairedMetrics, attribute_changes, score_changes
from archdrift.experiments.paired import MASTER, REVIEW, Inventory, audit_suite
from archdrift.experiments.runner import GroundTruth, load_ground_truth, reconstruct_evidence
from archdrift.model.graph import ReconstructionMode, RelationIdentity


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    system_id: str
    category: Literal["reference_omission", "reconstruction_error"]
    relations: tuple[RelationIdentity, ...]
    basis: str


class PairResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    system_id: str
    mutation_id: str
    mode: ReconstructionMode
    expected_contracts: tuple[str, ...]
    expected_relations: tuple[RelationIdentity, ...]
    baseline: dict[str, Any]
    mutant: dict[str, Any]
    changes: Attribution
    metrics: PairedMetrics | None


def _observation(
    view: ReconstructionResult, truth: GroundTruth, reviews: list[Review]
) -> dict[str, Any]:
    graph = view.graph
    report = evaluate_contract_document(graph, truth.contracts)
    coverage = evaluate_baseline_coverage(baseline=truth.baseline, observed=graph)
    extra = coverage.unexpected_relation_identities
    labels = {
        edge: r.category
        for r in reviews
        if r.system_id == graph.metadata.system_id
        for edge in r.relations
    }
    # Preserve graph identities, support kinds and full violation locators.
    violations: dict[str, list[dict[str, Any]]] = {}
    for evaluation in report.evaluations:
        for relation in evaluation.violating_relations:
            support = view.get_relation_support(relation.identity)
            assert support is not None
            violations.setdefault(evaluation.contract_id, []).extend(
                {"relation": relation.identity, **e.model_dump(mode="json", exclude_none=True)}
                for e in support.evidence
            )
    return {
        "available": bool(graph.nodes),
        "variant": graph.metadata.variant,
        "nodes": sorted(graph.node_ids),
        "relations": [
            {
                "identity": s.relation.identity,
                "support": dict(sorted(Counter(e.type.value for e in s.evidence).items())),
            }
            for s in view.relation_support
        ],
        "contract_verdicts_on_graph": {e.contract_id: e.status.value for e in report.evaluations},
        "violation_evidence": violations,
        "reference_discrepancy": {
            "reference_nodes": coverage.baseline_node_count,
            "reference_relations": coverage.baseline_relation_count,
            "observed_reference_nodes": coverage.observed_baseline_node_count,
            "observed_reference_relations": coverage.observed_baseline_relation_count,
            "extra_nodes": sorted(coverage.unexpected_node_ids),
            "extra_relations": [
                {"identity": edge, "review": labels.get(edge, "unadjudicated")}
                for edge in sorted(extra)
            ],
            "unobserved_nodes": sorted(coverage.not_observed_node_ids),
            "unobserved_relations": sorted(coverage.not_observed_relation_identities),
        }
        if graph.nodes
        else None,
    }


def _views(group: EvidenceGraphViews) -> tuple[ReconstructionResult, ...]:
    return group.non_runtime, group.runtime, group.fused


def _counts(metric: SetDetectionMetrics) -> dict[str, int | float | None]:
    return {
        **metric.model_dump(),
        "predicted": metric.predicted_positive_count,
        "expected": metric.expected_positive_count,
        "precision": metric.precision,
        "recall": metric.recall,
        "f1": metric.f1,
    }


def _aggregate(rows: list[PairResult], legacy: list[dict[str, str]]) -> dict[str, Any]:
    measured = [r.metrics for r in rows if r.metrics is not None]

    def old_counts(name: str) -> SetDetectionMetrics:
        return SetDetectionMetrics(
            true_positive=sum(int(r[name + "_tp"]) for r in legacy),
            false_positive=sum(int(r[name + "_fp"]) for r in legacy),
            false_negative=sum(int(r[name + "_fn"]) for r in legacy),
        )

    return {
        "cases": len(rows),
        "comparable": len(measured),
        "legacy_detections": sum(
            int(r["contract_tp"]) > 0 and int(r["contract_fn"]) == 0 for r in legacy
        ),
        "legacy_contracts": _counts(old_counts("contract")),
        "legacy_structural": _counts(old_counts("structural")),
        "observed_matches": sum(m.detected for m in measured),
        "confirmed_declaration_matches": sum(m.confirmed for m in measured),
        **{
            key: _counts(combine_detection_metrics(*(getattr(m, key) for m in measured)))
            for key in (
                "contracts",
                "structural",
                "relations",
                "confirmed_contracts",
                "confirmed_relations",
            )
        },
    }


def _summary(row: PairResult) -> dict[str, Any]:
    m, a = row.metrics, row.changes
    return {
        "system": row.system_id,
        "mutation": row.mutation_id,
        "mode": row.mode.value,
        "comparable": a.comparable,
        "expected": " ".join(row.expected_contracts),
        "pre_existing": " ".join(a.pre_existing),
        "newly_observed": " ".join(a.newly_observed),
        "confirmed_declaration": " ".join(a.confirmed_new_declarations),
        "uncertain_introduction": " ".join(a.uncertain_introduction),
        "resolved_declaration": " ".join(a.resolved_declarations),
        "uncertain_resolution": " ".join(a.uncertain_resolution),
        "observed_match": m.detected if m else None,
        "confirmed_match": m.confirmed if m else None,
        **{
            f"{label}_{field}": value
            for label in ("contracts", "structural", "relations")
            for field, value in (_counts(getattr(m, label)) if m else {}).items()
        },
    }


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run_paired_suite(root: Path, output: Path) -> None:
    root = root.resolve()
    inventory, cases = audit_suite(root)
    reviews = TypeAdapter(list[Review]).validate_python(
        yaml.safe_load((root / REVIEW).read_bytes())
    )
    results = []
    reference_conformance = {}
    for case, audit in zip(cases, inventory.cases, strict=True):
        before = reconstruct_evidence(root, case, role="baseline", revision=audit.commit)
        after = reconstruct_evidence(root, case, role="mutant", revision=audit.commit)
        truth = load_ground_truth(root, case)
        reference_conformance[case.system_id] = {
            item.contract_id: item.status.value for item in truth.baseline_conformance.evaluations
        }
        for baseline, mutant in zip(_views(before), _views(after), strict=True):
            mode = baseline.graph.metadata.reconstruction_mode
            assert mode is not None
            changes = attribute_changes(
                baseline,
                mutant,
                truth.contracts,
                matched_descriptors=audit.matched_descriptors,
            )
            results.append(
                PairResult(
                    system_id=case.system_id,
                    mutation_id=case.variant,
                    mode=mode,
                    expected_contracts=tuple(sorted(truth.oracle.expected_violated_contracts)),
                    expected_relations=tuple(
                        sorted(truth.oracle.expected_delta.added_relation_identities)
                    ),
                    baseline=_observation(baseline, truth, reviews),
                    mutant=_observation(mutant, truth, reviews),
                    changes=changes,
                    metrics=score_changes(baseline, mutant, changes, truth.oracle),
                )
            )
    with (root / MASTER / "suite-summary.csv").open(encoding="utf-8", newline="") as stream:
        legacy = list(csv.DictReader(stream))
    totals = {
        mode.value: _aggregate(
            [row for row in results if row.mode == mode],
            [row for row in legacy if row["evidence_mode"] == mode.value],
        )
        for mode in ReconstructionMode
    }
    output.mkdir(parents=True, exist_ok=True)
    data = {
        "suite_id": inventory.suite_id,
        "overall": totals,
        "reference_conformance": reference_conformance,
        "reference_review": [r.model_dump() for r in reviews],
        "results": [r.model_dump(mode="json") for r in results],
    }
    for filename, doc in (
        ("evidence-inventory", inventory.model_dump()),
        ("paired-mutation-results", data),
    ):
        (output / f"{filename}.json").write_text(
            json.dumps(doc, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    summary = [_summary(r) for r in results]
    _write_csv(
        output / "paired-mutation-summary.csv",
        summary,
        list(dict.fromkeys(k for row in summary for k in row)),
    )
    violations = [
        {
            "mutation": r.mutation_id,
            "mode": r.mode.value,
            "contract": contract,
            "baseline_records": len(r.baseline["violation_evidence"][contract]),
            "mutant_records": len(r.mutant["violation_evidence"].get(contract, [])),
            "persisting": contract in r.changes.persisting,
            "resolved_declaration": contract in r.changes.resolved_declarations,
        }
        for r in results
        for contract in r.changes.pre_existing
    ]
    _write_csv(
        output / "baseline-violations.csv",
        violations,
        [
            "mutation",
            "mode",
            "contract",
            "baseline_records",
            "mutant_records",
            "persisting",
            "resolved_declaration",
        ],
    )
    (output / "empirical-validity-report.md").write_text(
        _report(inventory, results, totals, reviews), encoding="utf-8", newline="\n"
    )


def _report(
    inventory: Inventory, results: list[PairResult], totals: dict[str, Any], reviews: list[Review]
) -> str:
    def names(values: list[str]) -> str:
        return ", ".join(values) or "none"

    cases = inventory.cases
    missing = [p for c in cases for p in c.missing]
    captures = [role for c in cases for role in (c.baseline, c.mutant)]
    recovered = {c.baseline.files.snapshot for c in cases if c.baseline_snapshot != "unavailable"}
    lines = [
        "# JSS Phase 1 empirical validity report",
        "",
        f"Offline reanalysis of {len(cases)} frozen pairs. No workloads were run. "
        "The historical results retain the original pooled trace analysis. Each observation "
        "below uses only the evidence for its own role.",
        "",
        "| Mode | Historical matches | Comparable pairs | Paired matches | "
        "Confirmed new declarations | Uncertain matches |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, group in totals.items():
        n, k = group["cases"], group["comparable"]
        seen, confirmed = group["observed_matches"], group["confirmed_declaration_matches"]
        lines.append(
            f"| {mode} | {group['legacy_detections']}/{n} | {k}/{n} | {seen}/{k} | "
            f"{confirmed}/{k} | {seen - confirmed}/{k} |"
        )
    lines.extend(
        [
            "",
            "A paired match requires all oracle contract IDs and structural additions to be "
            "newly observed. A match alone cannot establish introduction. A confirmed declaration "
            "requires comparable pinned and mutant descriptors covering both endpoints and a new "
            "configuration-backed relation. Confirmation applies only to the declaration within "
            "the acquisition profile. Source matches indicate potential interactions. Runtime "
            "spans establish observations under the recorded workload. Neither silence nor a "
            "graph-level SATISFIED verdict proves architectural absence.",
            "",
            "## Micro-aggregated detection",
            "",
            "| Mode | Measure | TP | FP | FN | Predicted | Expected | Precision | Recall | F1 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for mode, group in totals.items():
        for key, label in (
            ("legacy_contracts", "Historical contracts"),
            ("contracts", "Newly observed contracts"),
            ("confirmed_contracts", "Confirmed declaration contracts"),
            ("legacy_structural", "Historical structural"),
            ("structural", "Paired nodes and relations"),
            ("relations", "Paired relations"),
            ("confirmed_relations", "Confirmed declarations"),
        ):
            m = group[key]
            rates = " | ".join(
                "N/A" if m[k] is None else f"{m[k]:.3f}" for k in ("precision", "recall", "f1")
            )
            lines.append(
                f"| {mode} | {label} | {m['true_positive']} | {m['false_positive']} | "
                f"{m['false_negative']} | {m['predicted']} | {m['expected']} | {rates} |"
            )
    lines.extend(
        [
            "",
            "Precision uses all predicted additions. Recall uses every oracle positive in "
            "comparable pairs, including undetected and unevaluable targets. F1 is their harmonic "
            "mean. N/A indicates an undefined ratio. A missing modality makes its pair and the "
            "full fusion comparison unavailable. Those cases remain in the cohort. A false "
            "positive here means unmatched to the oracle. It need not be a reconstruction error. "
            "No true-negative universe is assumed. No removal is inferred from trace silence.",
            "",
            "## Attribution by case",
            "",
        ]
    )
    for mode in ReconstructionMode:
        rows = [r for r in results if r.mode == mode]
        lines.extend([f"### {mode.value}", ""])
        for label, ids in (
            (
                "Confirmed declarations",
                [r.mutation_id for r in rows if r.metrics and r.metrics.confirmed],
            ),
            (
                "Uncertain introductions",
                [
                    r.mutation_id
                    for r in rows
                    if r.metrics and r.metrics.detected and not r.metrics.confirmed
                ],
            ),
            (
                "Undetected targets",
                [r.mutation_id for r in rows if r.metrics and not r.metrics.detected],
            ),
            ("Unavailable pairs", [r.mutation_id for r in rows if not r.metrics]),
        ):
            lines.append(f"- **{label}** — {names(ids)}")
        lines.append("")
    lines.extend(["## AS-C001 in the recorded checkout calls", ""])
    for r in results:
        if r.mode is ReconstructionMode.RUNTIME and r.mutation_id in {"AS-M02", "AS-M03"}:
            lines.append(f"**{r.mutation_id}**")
            for role, view in (("Baseline", r.baseline), ("Mutant", r.mutant)):
                support = view["violation_evidence"].get("AS-C001", [])
                locators = names([f"`{e['locator']}`" for e in support])
                unit = "span" if len(support) == 1 else "spans"
                lines.append(f"- {role} has {len(support)} supporting {unit}. {locators}")
            if "AS-C001" in r.changes.persisting:
                lines.extend(
                    [
                        "",
                        "The checkout → recommendation call was already present in "
                        "this baseline. It remains a conformance violation and contributes "
                        "no newly observed contract prediction. Its origin is unresolved.",
                    ]
                )
            lines.append("")
    lines.extend(
        [
            "## Structural discrepancies",
            "",
            "Each graph in the JSON includes node and relation coverage against the curated "
            "reference, all extra and unobserved identities, support types and graph verdicts. "
            "The following manual review uses the locked sources. Labels never affect scoring. "
            "Other unmatched edges remain unadjudicated.",
            "",
            "| Mode | Role | Reference relations observed | Extra relations | "
            "Graph checks evaluable | Violations |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for mode in ReconstructionMode:
        for role in ("baseline", "mutant"):
            views = [getattr(r, role) for r in results if r.mode == mode and r.changes.comparable]
            coverage = [v["reference_discrepancy"] for v in views]
            seen = sum(c["observed_reference_relations"] for c in coverage)
            expected = sum(c["reference_relations"] for c in coverage)
            extra = sum(len(c["extra_relations"]) for c in coverage)
            checks = Counter(
                status for v in views for status in v["contract_verdicts_on_graph"].values()
            )
            evaluable = checks.total() - checks["NOT_EVALUABLE"]
            lines.append(
                f"| {mode.value} | {role} | {seen}/{expected} | {extra} | "
                f"{evaluable}/{checks.total()} | {checks['VIOLATED']} |"
            )
    lines.extend(
        [
            "",
            "Counts sum over comparable case pairs. Repeated baseline evidence contributes "
            "once per pair. Graph evaluability depends on node presence and cannot establish "
            "evidence completeness.",
            "",
        ]
    )
    for review in reviews:
        edges = names([" ".join(edge) for edge in review.relations])
        lines.append(
            f"- {review.system_id} ({review.category.replace('_', ' ')}) `{edges}`. {review.basis}"
        )
    lines.extend(["", "### Unmatched paired additions", ""])
    for r in results:
        if r.metrics and r.metrics.structural.false_positive:
            added = list(r.changes.added_nodes) + [
                " ".join(e) for e in r.metrics.unexpected_relations
            ]
            lines.append(f"- {r.mutation_id} {r.mode.value} includes {names(added)}.")
    lines.extend(
        [
            "",
            "## Evidence and limits",
            "",
            f"- Checked {sum(c.verified_master_inputs for c in cases)} historical input entries "
            "against the master SHA-256 manifest, including repeated inputs. The inventory also "
            "hashes ancillary files outside that manifest.",
            f"- The original pairs lacked normalized baseline snapshots. Reacquired "
            f"{len(recovered)} shared snapshots offline with the original profiles and verified "
            "pins. The acquisition records identify the rules and configuration. "
            f"{sum(c.matched_descriptors for c in cases)}/{len(cases)} pairs have matching "
            "declared resources, types and descriptor names. This check cannot establish "
            "exhaustive source coverage or identical deployment environments.",
            "- The original static runner did not apply the recommendation profile exclusions. "
            "Archived Astronomy Shop scans list demo_pb2.py and demo_pb2_grpc.py. Neither "
            "contributed a finding. Reacquisition preserved the original runner behavior.",
            f"- **Missing or unverifiable analysis inputs** — {names(missing)}.",
            f"- {sum(c.workload_passed is True for c in captures)}/{len(captures)} execution "
            "records report a successful workload. "
            f"{sum(c.trace_hash_in_record is True for c in captures)}/{len(captures)} bind "
            "the trace by digest. Record checks ignore all detector flags. No baseline span "
            "identity overlaps a mutant capture.",
            "- Cases without independent workload or trace-hash confirmation include "
            + names(
                [
                    c.mutation_id
                    for c in cases
                    if any(
                        x.workload_passed is not True or x.trace_hash_in_record is not True
                        for x in (c.baseline, c.mutant)
                    )
                ]
            )
            + ". The Astronomy Shop records document preparation. They cannot verify "
            "the running image or the cause of AS-C001.",
            "- Byte-identical baseline groups are "
            + " and ".join(names(ids) for ids in inventory.shared_baseline_traces.values())
            + ". These cases share observations and cannot be treated as independent trials.",
            "- No finite trace here establishes exhaustive interaction coverage. Misses and "
            "uncertain matches remain in the results. No new runtime execution was attempted.",
            "",
        ]
    )
    return "\n".join(lines)
