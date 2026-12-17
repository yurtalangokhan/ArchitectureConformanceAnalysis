"""Integrity checks and independent reconstruction for the frozen cohort."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from archdrift.adapters.base import resolve_repository_path
from archdrift.experiments.evidence_snapshot import load_observation_snapshot
from archdrift.experiments.recorded_paths import recorded_id
from archdrift.experiments.runner import (
    CaseDefinition,
    ExperimentConsistencyError,
    NonRuntimeEvidenceConfig,
    RuntimeEvidenceConfig,
    load_case_definition,
)
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.subjects import LockedSubject, load_subject_lock
from archdrift.experiments.suite import (
    InputArtifactDigest,
    compute_implementation_fingerprint,
    digest_file,
    load_suite_definition,
)
from archdrift.model.mutation_implementation import load_mutation_implementation_manifest
from archdrift.model.observation import NormalizedNodeObservation

SUITE = "cases/study/baseline-v1.yaml"
REVIEW = "cases/study/reference-review.yaml"
MASTER = "results/real-experiments/master"
LOCK = "cases/subjects.lock.yaml"
IMPLEMENTATIONS = "mutations/implementation-manifest.yaml"


class EvidenceFiles(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    snapshot: str
    trace: str
    execution: str


class PairedCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    case_file: str
    baseline: EvidenceFiles
    mutant: EvidenceFiles

    @model_validator(mode="after")
    def separate_roles(self) -> Self:
        before = {Path(p) for p in self.baseline.model_dump().values()}
        after = {Path(p) for p in self.mutant.model_dump().values()}
        if before & after or len(before | after) != 6:
            raise ValueError("Overlapping baseline and mutant inputs")
        return self


class PairedSuite(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"]
    suite_id: str
    cases: tuple[PairedCase, ...]


class CaptureAudit(BaseModel):
    model_config = ConfigDict(frozen=True)

    files: EvidenceFiles
    unique_spans: int
    reused_from: str | None
    workload_passed: bool | None
    trace_hash_in_record: bool | None
    patch_hash_in_record: bool | None
    applied_diff_sha256: str | None
    execution_record_present: bool


class CaseAudit(BaseModel):
    model_config = ConfigDict(frozen=True)

    mutation_id: str
    system_id: str
    commit: str
    patch: str
    baseline: CaptureAudit
    mutant: CaptureAudit
    baseline_snapshot: Literal["offline_reacquisition", "unavailable"]
    matched_descriptors: bool
    missing: tuple[str, ...]
    verified_master_inputs: int


class Inventory(BaseModel):
    model_config = ConfigDict(frozen=True)

    suite_id: str
    implementation_fingerprint: str
    artifacts: tuple[InputArtifactDigest, ...]
    shared_baseline_traces: dict[str, list[str]]
    cases: tuple[CaseAudit, ...]


def _capture(
    root: Path,
    case: CaseDefinition,
    role: str,
    files: EvidenceFiles,
    commit: str,
    patch: InputArtifactDigest,
    artifacts: dict[str, InputArtifactDigest],
) -> tuple[CaptureAudit, set[tuple[str, str]]]:
    """Inspect original identifiers and workload records without detector decisions."""
    record = (
        json.loads((root / files.execution).read_bytes()) if files.execution in artifacts else {}
    )
    spans: set[tuple[str, str]] = set()
    if files.trace in artifacts:
        document = json.loads((root / files.trace).read_bytes())
        spans = {
            (span["traceId"], span["spanId"])
            for resource in document["resourceSpans"]
            for scope in resource["scopeSpans"]
            for span in scope["spans"]
        }
        if not spans:
            raise ExperimentConsistencyError(f"Empty capture: {files.trace}")
    if files.execution in artifacts and (
        record.get("variant") != role
        or record.get("mutation_id") != case.variant
        or record.get("system_id") != case.system_id
        or record.get("baseline_commit") != commit
    ):
        raise ExperimentConsistencyError(f"Execution identity mismatch: {files.execution}")
    trace_hash = record.get("trace_sha256") or record.get("artifacts_sha256", {}).get(
        "traces.otlp.json"
    )
    trace_ok = (
        artifacts[files.trace].sha256 == trace_hash
        if (files.trace in artifacts and trace_hash)
        else None
    )
    patch_ok = record["patch_sha256"] == patch.sha256 if record.get("patch_sha256") else None
    if trace_ok is False or patch_ok is False:
        raise ExperimentConsistencyError(f"Execution digest mismatch: {files.execution}")
    workload = record.get("workload")
    passed = None
    if isinstance(workload, dict):
        passed = workload.get("passed")
    elif isinstance(workload, list):
        passed = bool(workload) and all(200 <= step["status"] < 300 for step in workload)
    return CaptureAudit(
        files=files,
        unique_spans=len(spans),
        reused_from=record.get("reused_from"),
        workload_passed=passed,
        trace_hash_in_record=trace_ok,
        patch_hash_in_record=patch_ok,
        applied_diff_sha256=record.get("applied_diff_sha256"),
        execution_record_present=files.execution in artifacts,
    ), spans


def _verified_snapshot(
    root: Path, subject: LockedSubject, snapshot: str, artifacts: dict[str, InputArtifactDigest]
) -> bool:
    path = resolve_repository_path(root, snapshot)
    acquisition = path.with_name("acquisition.json")
    profiles = root / "cases/real-evidence.yaml"
    if not path.is_file() or not acquisition.is_file() or not profiles.is_file():
        return False
    record = json.loads(acquisition.read_bytes())
    profile = load_non_runtime_evidence_profile(profiles, subject_id=subject.id)
    if (
        record["commit"] != subject.commit
        or record["system_id"] != subject.id
        or record["repository"] != subject.repository
        or record["profile"] != profile.model_dump(mode="json")
        or record["snapshot"]
        != {**digest_file(root=root, path=path).model_dump(), "path": recorded_id(snapshot)}
    ):
        return False
    for item in record["inputs"]:
        source = resolve_repository_path(root, item["path"])
        if not source.is_file() or digest_file(root=root, path=source).model_dump() != item:
            return False
        artifacts[item["path"]] = InputArtifactDigest.model_validate(item)
    for source in (path, acquisition):
        artifact = digest_file(root=root, path=source)
        artifacts[artifact.path] = artifact
    return True


def _descriptor_scope(snapshot: Path) -> set[tuple[str, str, str, str]]:
    """Compare explicit resources, never endpoints inferred from spans or source matches."""
    return {
        (o.endpoint.id, o.endpoint.type.value, e.type.value, Path(e.artifact).name)
        for o in load_observation_snapshot(snapshot).observations
        if isinstance(o, NormalizedNodeObservation)
        for e in o.evidence
    }


def audit_suite(root: Path) -> tuple[Inventory, list[CaseDefinition]]:
    """Only admit role-bound captures matched against the original manifest."""
    suite = PairedSuite.model_validate(yaml.safe_load((root / SUITE).read_bytes()))
    frozen = json.loads((root / MASTER / "suite-manifest.json").read_bytes())
    master = load_suite_definition(root / "cases/real/master-suite.yaml")
    if (
        tuple(p.case_file for p in suite.cases) != master.cases
        or tuple(row["case_file"] for row in frozen["cases"]) != master.cases
    ):
        raise ExperimentConsistencyError("roster differs from historical master")
    subjects = {s.id: s for s in load_subject_lock(root / LOCK).subjects}
    implementations = load_mutation_implementation_manifest(root / IMPLEMENTATIONS)
    artifacts = {
        p: digest_file(root=root, path=root / p)
        for p in (
            SUITE,
            LOCK,
            IMPLEMENTATIONS,
            REVIEW,
            f"{MASTER}/suite-manifest.json",
            f"{MASTER}/suite-summary.csv",
        )
    }
    audits: list[CaseAudit] = []
    cases: list[CaseDefinition] = []
    shared: dict[str, list[str]] = defaultdict(list)
    baseline_spans: set[tuple[str, str]] = set()
    mutant_spans: set[tuple[str, str]] = set()
    for pair, historical in zip(suite.cases, frozen["cases"], strict=True):
        case = load_case_definition(root / pair.case_file)
        subject = subjects[case.system_id]
        implementation = implementations.require(case.variant)
        if (
            implementation.system_id != case.system_id
            or implementation.oracle != case.mutation_oracle
            or case.runtime.baseline_otlp_files != (pair.baseline.trace,)
            or case.runtime.otlp_files != (pair.mutant.trace,)
            or case.non_runtime.observation_files != (pair.mutant.snapshot,)
            or set(case.provenance_files) != {pair.baseline.execution, pair.mutant.execution}
        ):
            raise ExperimentConsistencyError(f"Role or implementation mismatch: {pair.case_file}")
        missing = []
        for entry in historical["artifacts"]:
            path = resolve_repository_path(root, entry["path"])
            if not path.is_file():
                missing.append(entry["path"])
                continue
            artifact = digest_file(root=root, path=path)
            if artifact.model_dump() != entry:
                raise ExperimentConsistencyError(f"Frozen input digest mismatch: {path}")
            artifacts[artifact.path] = artifact
        verified = len(historical["artifacts"]) - len(missing)
        patch = digest_file(root=root, path=root / implementation.patch)
        artifacts[patch.path] = patch
        recovered = _verified_snapshot(root, subject, pair.baseline.snapshot, artifacts)
        if not recovered:
            missing.append(pair.baseline.snapshot)
        before, left = _capture(
            root, case, "baseline", pair.baseline, subject.commit, patch, artifacts
        )
        after, right = _capture(root, case, "mutant", pair.mutant, subject.commit, patch, artifacts)
        baseline_spans.update(left)
        mutant_spans.update(right)
        if baseline_spans & mutant_spans:
            raise ExperimentConsistencyError("Baseline and mutant captures share span identities")
        if left:
            shared[artifacts[pair.baseline.trace].sha256].append(case.variant)
        scope = _descriptor_scope(root / pair.baseline.snapshot) if recovered else set()
        matched = (
            bool(scope)
            and pair.mutant.snapshot in artifacts
            and scope == _descriptor_scope(root / pair.mutant.snapshot)
        )
        audits.append(
            CaseAudit(
                mutation_id=case.variant,
                system_id=case.system_id,
                commit=subject.commit,
                patch=patch.path,
                baseline=before,
                mutant=after,
                baseline_snapshot="offline_reacquisition" if recovered else "unavailable",
                matched_descriptors=matched,
                missing=tuple(sorted(missing)),
                verified_master_inputs=verified,
            )
        )
        cases.append(
            case.model_copy(
                update={
                    "baseline_non_runtime": NonRuntimeEvidenceConfig(
                        observation_files=(pair.baseline.snapshot,) if recovered else ()
                    ),
                    "non_runtime": NonRuntimeEvidenceConfig(
                        observation_files=(pair.mutant.snapshot,)
                        if pair.mutant.snapshot in artifacts
                        else ()
                    ),
                    "runtime": RuntimeEvidenceConfig(
                        baseline_otlp_files=(pair.baseline.trace,) if left else (),
                        otlp_files=(pair.mutant.trace,) if right else (),
                    ),
                }
            )
        )
    # Inventory ancillary Compose and raw scan files too. These were outside
    # the master manifest and are not substituted for frozen observations.
    for path in sorted((root / "evidence/real/experiments").rglob("*.json")):
        if path.relative_to(root).as_posix() not in artifacts:
            item = digest_file(root=root, path=path)
            artifacts[item.path] = item
    return Inventory(
        suite_id=suite.suite_id,
        implementation_fingerprint=compute_implementation_fingerprint(root),
        artifacts=tuple(artifacts[key] for key in sorted(artifacts)),
        shared_baseline_traces={key: ids for key, ids in shared.items() if len(ids) > 1},
        cases=tuple(audits),
    ), cases
