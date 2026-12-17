"""Offline contract comparison comparison on the role-separated historical cohort."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from archdrift.analysis.ecac import (
    Assessment,
    Intent,
    Policy,
    Verdict,
    assess_document,
    naive_union,
)
from archdrift.analysis.fusion import EvidenceGraphViews
from archdrift.analysis.metrics import decision_metrics
from archdrift.experiments.paired import SUITE, CaseAudit, audit_suite
from archdrift.experiments.runner import load_ground_truth, reconstruct_evidence
from archdrift.model.contract import ArchitectureContractDocument
from archdrift.model.evidence import EvidenceRecord
from archdrift.model.graph import ReconstructionMode

METHODS = ("Naive Union", "ECAC")


class Comparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    mutation: str
    role: str
    mode: ReconstructionMode
    expected_violation: bool | None
    decisions: dict[str, Assessment]


def _compare(
    views: EvidenceGraphViews,
    audit: CaseAudit,
    role: str,
    document: ArchitectureContractDocument,
    expected: frozenset[str] | None,
    records: dict[str, EvidenceRecord],
) -> list[Comparison]:
    rows = []
    for view in (views.non_runtime, views.runtime, views.fused):
        mode = view.graph.metadata.reconstruction_mode
        assert mode is not None
        for support in view.relation_support:
            for e in support.evidence:
                records[e.fingerprint()] = e
        # Only structural connectors have corresponding historical model labels.
        intents = tuple(Intent) if mode == ReconstructionMode.FUSED else (Intent.STRUCTURAL,)
        for intent in intents:
            policy = Policy(intent=intent, scope_id=f"{audit.mutation_id}/{role}/{mode.value}")
            legacy = naive_union(view, document, policy=policy)
            ecac = assess_document(view, document, policy=policy)
            for left, right in zip(legacy, ecac, strict=True):
                if left.contract_id != right.contract_id:
                    raise ValueError("Unpaired contract decisions")
                label = None
                if expected is not None and intent == Intent.STRUCTURAL:
                    label = left.contract_id in expected
                rows.append(
                    Comparison(
                        mutation=audit.mutation_id,
                        role=role,
                        mode=mode,
                        expected_violation=label,
                        decisions=dict(zip(METHODS, (left, right), strict=True)),
                    )
                )
    return rows


def _summarize(rows: list[Comparison], records: dict[str, EvidenceRecord]) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []
    for mode in ReconstructionMode:
        for method in METHODS:
            scored = [
                (r.expected_violation, r.decisions[method])
                for r in rows
                if r.mode == mode and r.expected_violation is not None
            ]
            summary.append(
                {
                    "mode": mode.value,
                    "intent": Intent.STRUCTURAL.value,
                    "method": method,
                    **decision_metrics(scored, records),
                }
            )
    return summary


def _report(
    rows: list[Comparison], summary: list[dict[str, Any]], audits: tuple[CaseAudit, ...]
) -> str:
    def rate(value: float | None) -> str:
        return "N/A" if value is None else f"{value:.3f}"

    lines = [
        "# contract comparison — ECAC and Naive Union",
        "",
        f"Offline comparison of {len(audits)} frozen pairs. Both methods receive the same "
        "reconstruction, contracts and intent. No frozen input certifies exhaustive absence.",
        "",
        "## Mutant agreement with the historical structural model",
        "",
        "Each row scores the same contract instances against the controlled connector model. "
        "These labels describe model agreement. They cannot certify actual execution, real-world "
        "absence or the cause of a violation. Baselines are reported separately. Modes reuse "
        "the same cases and must not be pooled.",
        "",
        "| View | Method | TP | FP | Incorrect SAT | TN | Unknown + | Unknown − | P | R | F1 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summary:
        lines.append(
            f"| {s['mode']} | {s['method']} | {s['true_positive']} | {s['false_positive']} | "
            f"{s['incorrect_satisfactions']} | {s['true_negative']} | {s['unknown_positive']} | "
            f"{s['unknown_negative']} | {rate(s['precision'])} | {rate(s['recall'])} | "
            f"{rate(s['f1'])} |"
        )
    lines.extend(
        [
            "",
            "| View | Method | Decisions | Coverage | Unknown | Incorrect SAT / positives | "
            "Incorrect VIOL / negatives | Conditional accuracy | Effectiveness | Provenance |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for s in summary:
        lines.append(
            f"| {s['mode']} | {s['method']} | {s['definitive']}/{s['total']} | "
            f"{rate(s['decision_coverage'])} | {rate(s['unknown_rate'])} | "
            f"{rate(s['incorrect_satisfaction_rate'])} | {rate(s['incorrect_violation_rate'])} | "
            f"{rate(s['conditional_accuracy'])} | {rate(s['overall_effectiveness'])} | "
            f"{rate(s['provenance_completeness'])} |"
        )
    naive, ecac = [s for s in summary if s["mode"] == ReconstructionMode.FUSED.value]
    lines.extend(
        [
            "",
            f"On {ecac['total']} fused checks, incorrect satisfaction decisions numbered "
            f"{naive['incorrect_satisfactions']} for Naive Union and "
            f"{ecac['incorrect_satisfactions']} for ECAC. ECAC left "
            f"{ecac['unknown_positive']} of {ecac['expected_violations']} model positives and "
            f"{ecac['unknown_negative']} of {ecac['expected_satisfactions']} model negatives "
            "unresolved. A lower error count alone does not establish better overall accuracy.",
            "",
            "Recall includes every unresolved positive. Conditional accuracy uses only definitive "
            "decisions. Effectiveness divides correct decisions by all labels. Provenance "
            "requires located supporting evidence for a definitive verdict. A closed-world absence "
            "assumption has no such proof. N/A denotes a zero denominator.",
            "",
            "## Fused evidence by intent",
            "",
            "The narrower claims have no matching historical verdict oracle. The table reports "
            "mutant verdicts only. A positive structural witness can be a declaration, a possible "
            "source interaction or a recorded interaction.",
            "",
            "| Intent | Method | Satisfied | Violated | Unknown | Decisions / total |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    fused = [r for r in rows if r.mode == ReconstructionMode.FUSED]
    for intent in Intent:
        for method in METHODS:
            counts = Counter(
                r.decisions[method].verdict
                for r in fused
                if r.role == "mutant" and r.decisions[method].policy.intent == intent
            )
            n = counts.total()
            lines.append(
                f"| {intent.value} | {method} | {counts[Verdict.SATISFIED]} | "
                f"{counts[Verdict.VIOLATED]} | {counts[Verdict.UNKNOWN]} | "
                f"{n - counts[Verdict.UNKNOWN]}/{n} |"
            )

    lines.extend(
        [
            "",
            "## Fused target checks",
            "",
            "Each target comes from the independent mutation oracle. The last three columns "
            "give ECAC mutant verdicts by intent. A mutant violation with an unknown baseline "
            "does not establish introduction.",
            "",
            "| Case | Contract | Naive baseline → mutant | ECAC baseline → mutant | "
            "Declared | Potential | Observed |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    lookup = {
        (r.mutation, r.role, d.contract_id, d.policy.intent, method): d.verdict
        for r in fused
        for method, d in r.decisions.items()
    }
    persisting = []
    for r in fused:
        if r.expected_violation is None:
            continue
        cid = r.decisions["ECAC"].contract_id
        pairs = [
            (
                lookup[r.mutation, "baseline", cid, Intent.STRUCTURAL, method],
                r.decisions[method].verdict,
            )
            for method in METHODS
        ]
        if pairs[1] == (Verdict.VIOLATED, Verdict.VIOLATED):
            persisting.append(f"{r.mutation} {cid}")
        if r.expected_violation:
            transitions = [f"{a.value} → {b.value}" for a, b in pairs]
            narrow = [
                lookup[r.mutation, "mutant", cid, intent, "ECAC"].value
                for intent in Intent
                if intent != Intent.STRUCTURAL
            ]
            lines.append("| " + " | ".join([r.mutation, cid, *transitions, *narrow]) + " |")
    lines.extend(
        [
            "",
            "**Persistent structural violations** — " + (", ".join(persisting) or "none") + ". "
            "These remain in model agreement counts. They receive no credit as newly introduced "
            "violations.",
            "",
            "The frozen contracts are prohibitions and communication restrictions. The comparison "
            "therefore tests positive witnesses and abstention under incomplete evidence. "
            "It cannot measure empirical accuracy of certified absence or of other contract kinds. "
            "Shared captures and incomplete Astronomy Shop records limit attribution. "
            "See the [formal semantics](../../../docs/research/evidence-completeness.md) "
            "and the [baseline audit](../baseline-v1/empirical-validity-report.md).",
            "",
        ]
    )
    return "\n".join(lines)


def run_comparison(root: Path, output: Path) -> None:
    root = root.resolve()
    inventory, cases = audit_suite(root)
    records: dict[str, EvidenceRecord] = {}
    rows: list[Comparison] = []
    for case, audit in zip(cases, inventory.cases, strict=True):
        truth = load_ground_truth(root, case)
        if truth.mutant_conformance.not_evaluable_contract_ids:
            raise ValueError("Structural model contains unevaluable labels")
        for role in ("baseline", "mutant"):
            views = reconstruct_evidence(root, case, role=role, revision=audit.commit)
            expected = (
                frozenset(truth.oracle.expected_violated_contracts) if role == "mutant" else None
            )
            rows.extend(_compare(views, audit, role, truth.contracts, expected, records))

    summary = _summarize(rows, records)
    used = {ref for r in rows for d in r.decisions.values() for ref in d.support}
    data = {
        "suite": SUITE,
        "implementation_fingerprint": inventory.implementation_fingerprint,
        "inputs": {a.path: a.sha256 for a in inventory.artifacts},
        "cases": [c.model_dump(mode="json") for c in inventory.cases],
        "complete_slices": [],
        "evidence": {
            ref: records[ref].model_dump(mode="json", include={"artifact", "locator", "type"})
            for ref in sorted(used)
        },
        "summary": summary,
        "assessments": [r.model_dump(mode="json") for r in rows],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "assessments.json").write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    with (output / "comparison.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary)
    (output / "comparison.md").write_text(
        _report(rows, summary, inventory.cases), encoding="utf-8", newline="\n"
    )
