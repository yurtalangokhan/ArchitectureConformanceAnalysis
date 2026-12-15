"""Review and verify the JSS roster independently of observation and detection."""

import json
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from archdrift.analysis.ecac import Intent
from archdrift.experiments.mutation_validation import validate_mutation_set
from archdrift.experiments.paired import IMPLEMENTATIONS, LOCK
from archdrift.experiments.runner import CaseDefinition, GroundTruth, load_ground_truth
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.subjects import load_subject_lock
from archdrift.experiments.suite import digest_file
from archdrift.model.mutation_implementation import (
    load_corpus_manifest,
    load_mutation_implementation_manifest,
)

PLAN = Path("cases/jss/phase3-v1")
PROFILE = PLAN / "expanded-v1.yaml"
REVIEW = PLAN / "ground-truth-review.yaml"
EXTENSION = Path("mutations/jss/phase3-v1/implementation-manifest.yaml")
FREEZE = PLAN / "specifications.lock.json"
COUNTS = {"astronomy-shop": ("AS", 11), "eshop": ("ES", 11), "teastore": ("TS", 10)}


class SourceCheck(BaseModel):
    path: str
    contains: str


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    contract: str
    intent: Intent
    source_checks: tuple[SourceCheck, ...]
    validation: str
    unresolved: str
    workload: str
    profile: str
    compose: str | None = None


def reviews(root: Path) -> dict[str, Review]:
    data = yaml.safe_load((root / REVIEW).read_bytes())
    return {mid: Review.model_validate(row) for mid, row in data["cases"].items()}


def extension_ids(root: Path, system: str) -> tuple[str, ...]:
    """Select fresh runs solely by the versioned implementation roster."""
    manifest = load_mutation_implementation_manifest(root / EXTENSION)
    return tuple(item.mutation_id for item in manifest.implementations if item.system_id == system)


def planned_case(root: Path, system: str, mid: str) -> CaseDefinition:
    """A design for ground-truth review. Never supply placeholder observations."""
    profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=system)
    return CaseDefinition.model_validate(
        {
            "case_id": f"jss-{mid}",
            "system_id": system,
            "variant": mid,
            "baseline_graph": (PLAN / system / "baseline.yaml").as_posix(),
            "contract_document": (PLAN / system / "contracts.yaml").as_posix(),
            "mutation_oracle": f"mutations/{system}/{mid}.yaml",
            "components": [{"id": k, "type": v} for k, v in profile.node_types.items()],
            "non_runtime": {},
            "runtime": {},
        }
    )


def specification_hashes(root: Path) -> dict[str, str]:
    paths = {Path(LOCK), Path(IMPLEMENTATIONS), EXTENSION, REVIEW, PROFILE}
    for system in COUNTS:
        profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=system)
        paths.update(
            Path("rules/semgrep/packs") / f"{pack}.yaml"
            for source in profile.source_roots
            for pack in source.rule_packs
        )
        paths.update(PLAN / system / name for name in ("baseline.yaml", "contracts.yaml"))
    for item in load_corpus_manifest(root).implementations:
        paths.update([Path(item.patch), Path(item.oracle)])
    return {p.as_posix(): digest_file(root=root, path=root / p).sha256 for p in sorted(paths)}


def verify_freeze(root: Path) -> None:
    if json.loads((root / FREEZE).read_bytes()) != specification_hashes(root):
        raise ValueError("Frozen Phase 3 inputs changed. Use a new version.")


def require_fresh_case(root: Path, system: str, mutation: str) -> None:
    if mutation not in extension_ids(root, system):
        raise ValueError(f"Only new JSS implementations can be executed: {system}/{mutation}")
    verify_freeze(root)


def validate_plan(root: Path) -> dict[str, GroundTruth]:
    """Check the full roster and new labels offline, without any observations."""
    verify_freeze(root)
    manifest = load_corpus_manifest(root)
    pins = {s.id: s.commit for s in load_subject_lock(root / LOCK).subjects}
    review = reviews(root)
    truths = {}
    for system, (prefix, count) in COUNTS.items():
        expected = {f"{prefix}-M{i:02d}" for i in range(1, count + 1)}
        if {i.mutation_id for i in manifest.implementations if i.system_id == system} != expected:
            raise ValueError(f"Wrong corpus roster for {system}")
        for mid in extension_ids(root, system):
            row = review[mid]
            case = planned_case(root, system, mid)
            truth = load_ground_truth(root, case)
            baseline = truth.baseline_conformance
            if (
                case.mutation_oracle != manifest.require(mid).oracle
                or truth.baseline.metadata.revision != pins[system]
                or baseline.violated_contract_ids
                or baseline.not_evaluable_contract_ids
                or truth.mutant_conformance.not_evaluable_contract_ids
                or row.contract not in truth.oracle.expected_violated_contracts
                or not row.source_checks
                or row.profile != PROFILE.stem
            ):
                raise ValueError(f"Inconsistent baseline or labels for {mid}")
            truths[mid] = truth
    if len(manifest.implementations) != 32 or len(review) != 16 or set(truths) != set(review):
        raise ValueError("Incomplete corpus or review")
    return truths


def validate_corpus(root: Path) -> None:
    """Additionally verify local checkouts, patch applicability and source anchors."""
    validate_plan(root)
    manifest = load_corpus_manifest(root)
    lock = load_subject_lock(root / LOCK)
    review = reviews(root)
    for system in COUNTS:
        report = validate_mutation_set(
            project_root=root, system_id=system, subject_lock=lock, implementation_manifest=manifest
        )
        for item in report.mutations:
            mid = item.mutation_id
            if mid not in review:
                continue
            row = review[mid]
            for check in row.source_checks:
                path = root / "subjects" / system / check.path
                if check.contains not in path.read_text(encoding="utf-8"):
                    raise ValueError(f"Review anchor mismatch for {mid} in {check.path}")
