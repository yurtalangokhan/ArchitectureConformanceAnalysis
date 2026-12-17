"""Versioned source ablation outputs for the historical pairs and unexecuted extension."""

import csv
import json
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from archdrift.analysis.ecac import Verdict
from archdrift.analysis.metrics import decision_metrics
from archdrift.experiments.ablation import LABEL, SOURCE_ROOT, PairedView, RoleView, ablation_rows
from archdrift.experiments.corpus import FREEZE, PROFILE, reviews, validate_plan
from archdrift.experiments.ecac import METHODS
from archdrift.experiments.paired import LOCK, audit_suite
from archdrift.experiments.runner import GroundTruth, load_ground_truth
from archdrift.experiments.subjects import load_subject_lock
from archdrift.experiments.suite import digest_file
from archdrift.model.graph import RelationIdentity
from archdrift.model.mutation_implementation import load_corpus_manifest

Row = dict[str, Any]


def _edges(edges: Iterable[RelationIdentity]) -> str:
    return "|".join(" ".join(e) for e in sorted(edges))


def _roster(root: Path, truths: dict[str, GroundTruth]) -> list[Row]:
    review = reviews(root)
    manifest = load_corpus_manifest(root, include_supplement=False)
    pins = {s.id: s.commit for s in load_subject_lock(root / LOCK).subjects}
    rows = []
    for mid, truth in sorted(truths.items()):
        item = manifest.require(mid)
        plan = review.get(mid)
        expected = sorted(truth.oracle.expected_violated_contracts)
        delta = truth.oracle.expected_delta
        rows.append(
            {
                "system": item.system_id,
                "mutation": mid,
                "cohort": "planned" if plan else "historical",
                "commit": pins[item.system_id],
                "reference_revision": truth.baseline.metadata.revision,
                "patch": item.patch,
                "oracle": item.oracle,
                "expected_additions": _edges(delta.added_relation_identities),
                "expected_removals": _edges(delta.removed_relation_identities),
                "expected_violations": "|".join(expected),
                "contract_types": "|".join(
                    truth.contracts.get_contract(cid).type for cid in expected
                ),
                "review_intent": plan.intent if plan else None,
                "planned_workload": plan.workload if plan else None,
                "limitation": plan.unresolved if plan else None,
            }
        )
    return rows


def _observed(role: RoleView) -> Row:
    reconstruction = role.view.reconstruction
    row: Row = {
        "unavailable": "+".join(LABEL[f] for f in role.view.unavailable),
        "observations": role.view.observations,
        "relations": _edges(reconstruction.graph.relation_identities) if reconstruction else None,
    }
    for method in METHODS:
        for status in Verdict:
            row[f"{method.lower().replace(' ', '_')}_{status.value.lower()}"] = (
                "|".join(d.contract_id for d in role.decisions[method] if d.verdict == status)
                if reconstruction
                else None
            )
    return row


def _pair(pair: PairedView) -> Row:
    changes, scores = pair.changes, pair.scores
    row: Row = {
        "mutation": pair.oracle.mutation_id,
        "profile": pair.profile,
        "view": pair.combination,
        "expected_violations": "|".join(sorted(pair.oracle.expected_violated_contracts)),
        "expected_additions": _edges(pair.oracle.expected_delta.added_relation_identities),
    }
    for name, role in (("baseline", pair.baseline), ("mutant", pair.mutant)):
        row.update({f"{name}_{k}": v for k, v in _observed(role).items()})
    row.update(
        comparable=scores is not None,
        detected=scores.detected if scores else None,
        confirmed_declaration=scores.confirmed if scores else None,
        persisting="|".join(changes.persisting) if changes and scores else None,
        newly_observed="|".join(changes.newly_observed) if changes and scores else None,
        uncertain_introduction="|".join(changes.uncertain_introduction)
        if changes and scores
        else None,
        newly_observed_relations=_edges(changes.added_relations) if changes and scores else None,
        unexpected_relations=_edges(scores.unexpected_relations) if scores else None,
        no_longer_observed=_edges(changes.relations_no_longer_observed)
        if changes and scores
        else None,
    )
    return row


def _comparison(pairs: list[PairedView]) -> list[Row]:
    records = {
        record.fingerprint(): record
        for pair in pairs
        if (view := pair.mutant.view.reconstruction) is not None
        for support in view.relation_support
        for record in support.evidence
    }
    rows = []
    for method in METHODS:
        labelled = [
            (d.contract_id in p.oracle.expected_violated_contracts, d)
            for p in pairs
            for d in p.mutant.decisions.get(method, ())
        ]
        rows.append(
            {
                "profile": pairs[0].profile,
                "view": pairs[0].combination,
                "method": method,
                "mutants": sum(bool(p.mutant.decisions) for p in pairs),
                "unavailable_mutants": sum(not p.mutant.decisions for p in pairs),
                **decision_metrics(labelled, records),
            }
        )
    return rows


def _rate(hits: int, total: int) -> str:
    return f"{hits}/{total}" if total else "N/A"


def _report(roster: list[Row], groups: dict[tuple[str, str], list[PairedView]]) -> str:
    historical = sum(r["cohort"] == "historical" for r in roster)
    lines = [
        "# Evidence ablations on the original cohort",
        "",
        f"The [roster](corpus.csv) contains {len(roster)} controlled mutations. "
        f"Only the {historical} historical pairs contribute observations. "
        f"The {len(roster) - historical} additional designs have checked graph transformations "
        "and no execution results in this analysis.",
        "",
        "## Paired changes",
        "",
        "A match requires every expected relation addition and every target violation to be "
        "newly observed relative to the paired baseline. Confirmation is limited to new "
        "declarations with matched descriptor coverage. The remaining matches cannot establish "
        "when an interaction first became possible.",
        "",
        "| Profile | Evidence | Scored / historical pairs | Matches / scored | "
        "Confirmed declarations / scored | Misses |",
        "|---|---|---:|---:|---:|---|",
    ]
    for (profile, view), pairs in groups.items():
        scored = [p.scores for p in pairs if p.scores is not None]
        misses = [p.oracle.mutation_id for p in pairs if p.scores and not p.scores.detected]
        lines.append(
            f"| {profile} | {view} | {len(scored)}/{len(pairs)} | "
            f"{_rate(sum(s.detected for s in scored), len(scored))} | "
            f"{_rate(sum(s.confirmed for s in scored), len(scored))} | "
            f"{', '.join(misses) or ('none' if scored else 'N/A')} |"
        )
    lines.extend(
        [
            "",
            "## Matched source profile comparison",
            "",
            "The original TeaStore profile had no source roots. Each comparison below uses only "
            "cases scored under both profiles. A newly available source scan expands coverage. "
            "It cannot by itself demonstrate an improvement on matched cases.",
            "",
            "| Evidence | Common pairs | Original matches | Expanded matches | Gained | Lost |",
            "|---|---:|---:|---:|---|---|",
        ]
    )
    for profile, view in groups:
        if profile != "original" or "Source" not in view:
            continue
        left, right = (
            {p.oracle.mutation_id: p.scores.detected for p in groups[name, view] if p.scores}
            for name in ("original", PROFILE.stem)
        )
        common = sorted(left.keys() & right.keys())
        gain = [mid for mid in common if right[mid] and not left[mid]]
        loss = [mid for mid in common if left[mid] and not right[mid]]
        lines.append(
            f"| {view} | {len(common)} | {_rate(sum(left[m] for m in common), len(common))} | "
            f"{_rate(sum(right[m] for m in common), len(common))} | "
            f"{', '.join(gain) or 'none'} | {', '.join(loss) or 'none'} |"
        )
    lines.extend(
        [
            "",
            "## Reading the evidence",
            "",
            "Source denotes potential interactions, Deployment denotes declared dependencies "
            "and Runtime denotes observations from finite traces. The expanded profile replaces "
            "only the source observations. Deployment and runtime inputs stay fixed. Missing "
            "families leave a view unavailable. A relation that disappears from a view may still "
            "exist. Repeated profiles, views and shared baseline captures are dependent.",
            "",
            "The [pair details](ablations.csv) retain baseline and mutant decisions, unexpected "
            "additions, persistent violations and unavailable families. The [contract metrics]"
            "(comparison.csv) compare Naive Union and ECAC on each available mutant against the "
            "historical structural model. These are separate denominators from the paired changes. "
            "Unknown positives count against recall. Blank ratios have zero denominators.",
            "",
            "The [input inventory](inputs.json) identifies the replay inputs. The "
            "[baseline audit](../baseline-v1/empirical-validity-report.md) describes the shared "
            "traces and gaps in historical execution records. No view certifies complete absence.",
            "",
        ]
    )
    return "\n".join(lines)


def _csv(path: Path, rows: list[Row]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run_ablations(root: Path, output: Path) -> None:
    root = root.resolve()
    truths = validate_plan(root)
    inventory, cases = audit_suite(root)
    groups: dict[tuple[str, str], list[PairedView]] = defaultdict(list)
    details = []
    artifacts = {a.path: a.sha256 for a in inventory.artifacts}
    paths = {root / FREEZE, root / "cases/real-evidence.yaml"}
    for case, audit in zip(cases, inventory.cases, strict=True):
        truths[case.variant] = load_ground_truth(root, case)
        for variant in ("baseline", case.variant):
            folder = root / SOURCE_ROOT / case.system_id / variant
            paths.update(folder / name for name in ("source.json", "acquisition.json"))
        for pair in ablation_rows(root, case, audit, truths[case.variant]):
            groups[pair.profile, pair.combination].append(pair)
            details.append(_pair(pair))
    roster = _roster(root, truths)
    for path in sorted(paths):
        if path.is_file():
            item = digest_file(root=root, path=path)
            artifacts[item.path] = item.sha256
    data = {
        "implementation_fingerprint": inventory.implementation_fingerprint,
        "inputs": artifacts,
        "unavailable": sorted(p.relative_to(root).as_posix() for p in paths if not p.is_file()),
        "cases": [a.model_dump(mode="json") for a in inventory.cases],
        "shared_baseline_traces": inventory.shared_baseline_traces,
    }
    comparison = [row for pairs in groups.values() for row in _comparison(pairs)]
    output.mkdir(parents=True, exist_ok=True)
    _csv(output / "corpus.csv", roster)
    _csv(output / "ablations.csv", details)
    _csv(output / "comparison.csv", comparison)
    (output / "inputs.json").write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (output / "ablations.md").write_text(_report(roster, groups), encoding="utf-8", newline="\n")
