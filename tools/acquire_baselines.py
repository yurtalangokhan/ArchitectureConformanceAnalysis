"""Reacquire or verify the historical non-runtime baselines offline. Never run a subject."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from archdrift.adapters.compose import ComposeAdapter
from archdrift.experiments.evidence_snapshot import NormalizedObservationSnapshot
from archdrift.experiments.non_runtime import NonRuntimeEvidenceRunner
from archdrift.experiments.recorded_paths import recorded_id
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.subjects import load_subject_lock, verify_subjects
from archdrift.experiments.suite import digest_file


def freeze(path: Path, content: str) -> None:
    """Reproduction checks bytes. Never replace an existing snapshot."""
    data = (content + "\n").encode()
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Reacquisition differs from {path}. Keep both versions separate.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    lock = load_subject_lock(root / "cases/subjects.lock.yaml")
    profiles = root / "cases/real-evidence.yaml"
    rules = root / "rules/semgrep/packs"
    os.environ.update(SEMGREP_SEND_METRICS="off", SEMGREP_ENABLE_VERSION_CHECK="0")
    for subject in verify_subjects(lock=lock, destination_root=root / "subjects"):
        profile = load_non_runtime_evidence_profile(profiles, subject_id=subject.id)
        if (root / profile.subject_root).resolve() != Path(subject.path):
            raise ValueError("Profile does not point to verified checkout")
        inputs = [
            profiles,
            *sorted(
                {
                    rules / f"{pack}.yaml"
                    for source in profile.source_roots
                    for pack in source.rule_packs
                }
            ),
        ]
        with TemporaryDirectory(dir=root) as scratch:
            stage = Path(scratch)
            os.environ["DOCKER_CONFIG"] = str(stage)
            result = NonRuntimeEvidenceRunner().run(
                project_root=root, profile=profile, rule_pack_root=rules, output_root=stage
            )
            deployment = result.deployment_observations
            if profile.compose:
                # Retain stable provenance only after comparing every rendered observation.
                rendered = root / "evidence/real/non-runtime" / subject.id / "compose.resolved.json"
                archived = ComposeAdapter(root, rendered, node_types=profile.node_types).collect()
                exclude = {"evidence": {"__all__": {"artifact"}}}
                if [o.model_dump(exclude=exclude) for o in deployment] != [
                    o.model_dump(exclude=exclude) for o in archived
                ]:
                    raise ValueError(
                        f"Archived and pinned Compose observations differ: {subject.id}"
                    )
                deployment = archived
                inputs.append(rendered)
            scans = {}
            for scan in sorted((stage / "source-static").rglob("*.json")):
                doc = json.loads(scan.read_bytes())
                if doc["errors"] or not doc["paths"]["scanned"]:
                    raise ValueError(f"Incomplete static scan: {scan}")
                scans[scan.relative_to(stage).as_posix()] = {
                    "version": doc["version"],
                    "files": len(doc["paths"]["scanned"]),
                }
            snapshot = NormalizedObservationSnapshot(
                system_id=subject.id,
                variant="baseline",
                observations=(*deployment, *result.source_static_observations),
            )
            destination = root / "evidence/study/baseline-v1" / subject.id
            path = destination / "observations.json"
            freeze(path, snapshot.model_dump_json(indent=2))
            record = {
                "system_id": subject.id,
                "commit": subject.commit,
                "repository": subject.repository,
                "profile": profile.model_dump(mode="json"),
                "inputs": [digest_file(root=root, path=p).model_dump() for p in inputs],
                "snapshot": {
                    **digest_file(root=root, path=path).model_dump(),
                    "path": recorded_id(path.relative_to(root).as_posix()),
                },
                "static_scans": scans,
                "unresolved_findings": result.static_resolution.unresolved_count,
            }
            freeze(destination / "acquisition.json", json.dumps(record, indent=2, sort_keys=True))
            print(subject.id, subject.commit, len(snapshot.observations), "observations")


if __name__ == "__main__":
    main()
