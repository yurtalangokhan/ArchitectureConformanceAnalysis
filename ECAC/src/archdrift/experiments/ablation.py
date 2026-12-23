"""Paired offline ablations. Hold the acquisition role and assessment intent fixed."""

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from archdrift.analysis.ecac import (
    FAMILY,
    Assessment,
    Intent,
    Policy,
    assess_document,
    naive_union,
)
from archdrift.analysis.non_runtime import Ablation, reconstruct_ablations
from archdrift.analysis.normalize import CanonicalCandidate, canonicalize_observation
from archdrift.analysis.paired import Attribution, PairedMetrics, attribute_changes, score_changes
from archdrift.analysis.static_observation import static_interactions_to_observations
from archdrift.experiments.corpus import FREEZE, PROFILE
from archdrift.experiments.evidence_snapshot import load_observation_snapshot
from archdrift.experiments.paired import CaseAudit
from archdrift.experiments.runner import (
    CaseDefinition,
    GroundTruth,
    collect_evidence_candidates,
)
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.model.contract import ArchitectureContractDocument
from archdrift.model.mutation import MutationOracle
from archdrift.model.source_static import StaticResolutionSet

LABEL = {Intent.POTENTIAL: "Source", Intent.DECLARED: "Deployment", Intent.OBSERVED: "Runtime"}
SOURCE_ROOT = Path("evidence/study/ablation-v1")
Role = Literal["baseline", "mutant"]


def _expanded(root: Path, audit: CaseAudit, role: Role) -> tuple[CanonicalCandidate, ...] | None:
    variant = "baseline" if role == "baseline" else audit.mutation_id
    folder = root / SOURCE_ROOT / audit.system_id / variant
    path = folder / "source.json"
    record = folder / "acquisition.json"
    if not path.is_file() or not record.is_file():
        return None
    data = json.loads(record.read_bytes())
    snapshot = load_observation_snapshot(path)
    patch = (
        hashlib.sha256((root / audit.patch).read_bytes()).hexdigest() if role == "mutant" else None
    )
    profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=audit.system_id)
    scans = data["scans"]
    resolution = StaticResolutionSet.model_validate(data["resolution"])
    if (
        data["commit"] != audit.commit
        or data["variant"] != variant
        or snapshot.variant != variant
        or data["system_id"] != audit.system_id
        or snapshot.system_id != audit.system_id
        or data["patch_sha256"] != patch
        or data["snapshot_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest()
        or data["specifications_sha256"] != hashlib.sha256((root / FREEZE).read_bytes()).hexdigest()
        or set(scans) != {source.path for source in profile.source_roots}
        or any(set(scans[s.path]["packs"]) != set(s.rule_packs) for s in profile.source_roots)
        or any(
            pack["files"] <= 0 or not pack["version"]
            for scan in scans.values()
            for pack in scan["packs"].values()
        )
        or snapshot.observations != static_interactions_to_observations(resolution.resolved)
    ):
        raise ValueError(f"Source provenance mismatch for {folder}")
    return tuple(canonicalize_observation(o) for o in snapshot.observations)


def _views(
    root: Path, case: CaseDefinition, audit: CaseAudit, role: Role, original_source: bool
) -> Iterator[tuple[str, Ablation]]:
    """Collect without consulting labels, expected changes or reference graphs."""
    original = collect_evidence_candidates(root, case, role=role)
    before = role == "baseline"
    variant = "baseline" if before else case.variant
    snapshots = (case.baseline_non_runtime if before else case.non_runtime).observation_files
    traces = case.runtime.baseline_otlp_files if before else case.runtime.otlp_files
    for name in ("original", PROFILE.stem):
        available = set[Intent]()
        if traces:
            available.add(Intent.OBSERVED)
        if snapshots:
            available.add(Intent.DECLARED)
        if name == "original":
            candidates = original
            if snapshots and original_source:
                available.add(Intent.POTENTIAL)
        else:
            source = _expanded(root, audit, role)
            if source is not None:
                available.add(Intent.POTENTIAL)
            # Replace just the source family, including support on mixed records.
            candidates = tuple(
                c.model_copy(update={"evidence": records})
                for c in original
                if (records := tuple(e for e in c.evidence if FAMILY[e.type] != Intent.POTENTIAL))
            ) + (source or ())
        for view in reconstruct_ablations(
            system_id=case.system_id,
            variant=variant,
            revision=audit.commit,
            candidates=candidates,
            available=frozenset(available),
        ):
            yield name, view


@dataclass(frozen=True)
class RoleView:
    view: Ablation
    decisions: dict[str, tuple[Assessment, ...]]


@dataclass(frozen=True)
class PairedView:
    profile: str
    combination: str
    baseline: RoleView
    mutant: RoleView
    oracle: MutationOracle
    changes: Attribution | None
    scores: PairedMetrics | None


def _assess(view: Ablation, scope: str, contracts: ArchitectureContractDocument) -> RoleView:
    if view.reconstruction is None:
        return RoleView(view, {})
    policy = Policy(intent=Intent.STRUCTURAL, scope_id=scope)
    return RoleView(
        view,
        {
            "Naive Union": naive_union(view.reconstruction, contracts, policy=policy),
            "ECAC": assess_document(view.reconstruction, contracts, policy=policy),
        },
    )


def ablation_rows(
    root: Path, case: CaseDefinition, audit: CaseAudit, truth: GroundTruth
) -> Iterator[PairedView]:
    if (case.system_id, case.variant) != (audit.system_id, audit.mutation_id):
        raise ValueError("Case and evidence inventory disagree")
    profile = load_non_runtime_evidence_profile(
        root / "cases/real-evidence.yaml", subject_id=case.system_id
    )
    before = _views(root, case, audit, "baseline", bool(profile.source_roots))
    after = _views(root, case, audit, "mutant", bool(profile.source_roots))
    if (
        truth.oracle.mutation_id != case.variant
        or truth.mutant_conformance.not_evaluable_contract_ids
    ):
        raise ValueError("Unevaluable historical structural labels")
    for (name, left), (other, right) in zip(before, after, strict=True):
        if name != other or left.families != right.families:
            raise ValueError("Ablations must have matched profiles and families")
        combination = "+".join(LABEL[f] for f in left.families)
        scope = f"{case.variant}/{name}/{combination}"
        baseline = _assess(left, f"{scope}/baseline", truth.contracts)
        mutant = _assess(right, f"{scope}/mutant", truth.contracts)
        changes = None
        scores = None
        if left.reconstruction is not None and right.reconstruction is not None:
            changes = attribute_changes(
                left.reconstruction,
                right.reconstruction,
                truth.contracts,
                matched_descriptors=audit.matched_descriptors,
            )
            scores = score_changes(left.reconstruction, right.reconstruction, changes, truth.oracle)
        yield PairedView(name, combination, baseline, mutant, truth.oracle, changes, scores)
