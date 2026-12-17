"""Reacquire only source-static evidence for the original frozen cohort, offline."""

import hashlib
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from acquire_baselines import freeze

from archdrift.experiments.corpus import FREEZE, PROFILE, verify_freeze
from archdrift.experiments.evidence_snapshot import NormalizedObservationSnapshot
from archdrift.experiments.non_runtime import NonRuntimeEvidenceRunner
from archdrift.experiments.paired import LOCK, audit_suite
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.static_runner import StaticEvidenceRunner, StaticScanResult
from archdrift.experiments.subjects import load_subject_lock, verify_subjects
from archdrift.model.source_static import SourceStaticFinding
from archdrift.model.static_profile import StaticEvidenceProfile


def git(path: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-c", "core.longpaths=true", *args], cwd=path)


class SourceScans(StaticEvidenceRunner):
    """Reuse only identical indexed source roots. Re-resolve bindings after every patch."""

    def __init__(self) -> None:
        super().__init__()
        self.cache: dict[str, tuple[StaticScanResult, dict[str, Any]]] = {}
        self.scans: dict[str, Any] = {}

    def run(
        self,
        *,
        profile: StaticEvidenceProfile,
        subject_root: Path,
        rule_pack_root: Path,
        output_root: Path,
    ) -> StaticScanResult:
        self.scans = {}
        findings: list[SourceStaticFinding] = []
        for source in profile.source_roots:
            index = git(subject_root, "ls-files", "--stage", "-z", "--", source.path)
            if not index:
                raise ValueError(f"Untracked source root: {source.path}")
            key = hashlib.sha256(index + source.model_dump_json().encode()).hexdigest()
            if key not in self.cache:
                print("Scanning", source.path, flush=True)
                result = super().run(
                    profile=profile.model_copy(update={"source_roots": (source,)}),
                    subject_root=subject_root,
                    rule_pack_root=rule_pack_root,
                    output_root=output_root,
                )
                stats: dict[str, Any] = {}
                for pack in source.rule_packs:
                    scan = output_root / source.service_id / f"{pack}.json"
                    doc = json.loads(scan.read_bytes())
                    if doc["errors"] or not doc["paths"]["scanned"]:
                        raise ValueError(f"Incomplete scan of {source.path}: {doc['errors']}")
                    stats[pack] = {"version": doc["version"], "files": len(doc["paths"]["scanned"])}
                self.cache[key] = result, stats
            result, stats = self.cache[key]
            self.scans[source.path] = {"indexed_source_and_rules": key, "packs": stats}
            findings.extend(result.findings)
        return StaticScanResult(subject_id=profile.subject_id, findings=tuple(findings))


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    verify_freeze(root)
    verify_subjects(lock=load_subject_lock(root / LOCK), destination_root=root / "subjects")
    inventory, _ = audit_suite(root)
    os.environ.update(SEMGREP_SEND_METRICS="off", SEMGREP_ENABLE_VERSION_CHECK="0")
    for subject in load_subject_lock(root / LOCK).subjects:
        profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=subject.id)
        scans = SourceScans()
        runner = NonRuntimeEvidenceRunner(static_runner=scans)
        variants = {
            a.mutation_id: root / a.patch for a in inventory.cases if a.system_id == subject.id
        }
        for variant, patch in {"baseline": None, **variants}.items():
            print(subject.id, variant, flush=True)
            with TemporaryDirectory(dir=root) as directory:
                stage = Path(directory)
                os.environ["DOCKER_CONFIG"] = directory
                source = stage / "source"
                git(
                    stage,
                    "clone",
                    "--local",
                    "--shared",
                    "-q",
                    "--no-checkout",
                    str(root / profile.subject_root),
                    "source",
                )
                git(source, "checkout", "-q", "--detach", subject.commit)
                if patch is not None:
                    git(source, "apply", "--index", "--whitespace=error", str(patch))
                result = runner.run(
                    project_root=stage,
                    profile=profile.model_copy(update={"subject_root": "source"}),
                    rule_pack_root=root / "rules/semgrep/packs",
                    output_root=stage / "scan",
                )
                snapshot = NormalizedObservationSnapshot(
                    system_id=subject.id,
                    variant=variant,
                    observations=result.source_static_observations,
                )
                out = root / "evidence/study/ablation-v1" / subject.id / variant
                freeze(out / "source.json", snapshot.model_dump_json(indent=2))
                record = {
                    "system_id": subject.id,
                    "variant": variant,
                    "commit": subject.commit,
                    "specifications_sha256": hashlib.sha256(
                        (root / FREEZE).read_bytes()
                    ).hexdigest(),
                    "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest()
                    if patch
                    else None,
                    "snapshot_sha256": hashlib.sha256(
                        (out / "source.json").read_bytes()
                    ).hexdigest(),
                    "scans": scans.scans,
                    "resolution": result.static_resolution.model_dump(mode="json"),
                }
                freeze(out / "acquisition.json", json.dumps(record, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
