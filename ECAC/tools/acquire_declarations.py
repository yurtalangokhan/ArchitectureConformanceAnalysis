"""Collect the frozen expanded non-runtime profile independently of runtime validity."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from acquire_baselines import freeze
from acquire_source_snapshots import SourceScans, git

from archdrift.experiments.acquisition import EVIDENCE, SUPPLEMENT_EVIDENCE, verify_inputs
from archdrift.experiments.corpus import (
    FREEZE,
    PROFILE,
    SUPPLEMENT_LOCK,
    extension_ids,
    validate_supplement,
)
from archdrift.experiments.evidence_snapshot import NormalizedObservationSnapshot
from archdrift.experiments.non_runtime import NonRuntimeEvidenceRunner
from archdrift.experiments.paired import LOCK
from archdrift.experiments.recorded_paths import recorded_id
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.static_runner import StaticScanResult
from archdrift.experiments.subjects import load_subject_lock, verify_subjects
from archdrift.model.source_static import StaticResolutionSet


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed_cache(root: Path, system: str, commit: str, scans: SourceScans) -> dict[str, str]:
    """Reuse raw findings only for identical Git indexes, service settings and frozen rules."""
    relative = f"evidence/study/ablation-v1/{system}/baseline/acquisition.json"
    expected = json.loads((root / "results/study/ablation-v1/inputs.json").read_bytes())["inputs"]
    if expected[relative] != digest(root / relative):
        raise ValueError(f"Invalid baseline acquisition for {system}")
    doc = json.loads((root / relative).read_bytes())
    if (
        doc["commit"] != commit
        or doc["variant"] != "baseline"
        or doc["system_id"] != system
        or doc["specifications_sha256"] != digest(root / FREEZE)
    ):
        raise ValueError("Baseline acquisition profile mismatch")
    findings = [r.finding for r in StaticResolutionSet.model_validate(doc["resolution"]).results]
    for prefix, entry in doc["scans"].items():
        selected = tuple(f for f in findings if f.path.startswith(prefix + "/"))
        scans.cache[entry["indexed_source_and_rules"]] = (
            StaticScanResult(subject_id=system, findings=selected),
            entry["packs"],
        )
    return {
        entry["indexed_source_and_rules"]: recorded_id(relative) for entry in doc["scans"].values()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--supplement", action="store_true", help="Acquire only TS-M11")
    supplement = parser.parse_args().supplement
    root = Path(__file__).resolve().parents[1]
    verify_inputs(root)
    if supplement:
        validate_supplement(root)
    lock = load_subject_lock(root / LOCK)
    verify_subjects(lock=lock, destination_root=root / "subjects")
    os.environ.update(SEMGREP_SEND_METRICS="off", SEMGREP_ENABLE_VERSION_CHECK="0")
    for subject in lock.subjects:
        if supplement and subject.id != "teastore":
            continue
        profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=subject.id)
        scans = SourceScans()
        cached = (
            seed_cache(root, subject.id, subject.commit, scans)
            if subject.id != "astronomy-shop"
            else {}
        )
        runner = NonRuntimeEvidenceRunner(static_runner=scans)
        variants = (
            ("TS-M11",) if supplement else ("baseline", "benign", *extension_ids(root, subject.id))
        )
        evidence = SUPPLEMENT_EVIDENCE if supplement else EVIDENCE
        for variant in variants:
            folder = root / evidence / subject.id / "non-runtime" / variant
            record = folder / "acquisition.json"
            snapshot = folder / "observations.json"
            patch = (
                None
                if variant in {"baseline", "benign"}
                else (root / "mutations/patches" / subject.id / f"{variant}.patch")
            )
            identity = {
                "system_id": subject.id,
                "variant": variant,
                "commit": subject.commit,
                "specifications_sha256": digest(root / (SUPPLEMENT_LOCK if supplement else FREEZE)),
                "patch_sha256": digest(patch) if patch else None,
            }
            if record.exists():
                previous = json.loads(record.read_bytes())
                if (
                    any(previous[k] != v for k, v in identity.items())
                    or digest(snapshot) != previous["snapshot_sha256"]
                ):
                    raise ValueError(f"Inconsistent frozen acquisition {variant}")
                continue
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
                if patch:
                    git(source, "apply", "--index", "--whitespace=error", str(patch))
                descriptor = (
                    profile.compose.files[0] if profile.compose else "src/eShop.AppHost/Program.cs"
                )
                if variant == "benign":
                    comment = "//" if profile.aspire else "#"
                    with (source / descriptor).open("a", encoding="utf-8", newline="\n") as stream:
                        # The historical control hashes include this exact comment.
                        stream.write(f"\n{comment} JSS documentation control\n")
                result = runner.run(
                    project_root=stage,
                    profile=profile.model_copy(update={"subject_root": "source"}),
                    rule_pack_root=root / "rules/semgrep/packs",
                    output_root=stage / "scan",
                )
                observations = (*result.deployment_observations, *result.source_static_observations)
                data = NormalizedObservationSnapshot(
                    system_id=subject.id, variant=variant, observations=observations
                )
                freeze(snapshot, data.model_dump_json(indent=2))
                metadata = {
                    **identity,
                    "descriptor": descriptor,
                    "descriptor_sha256": digest(source / descriptor),
                    "snapshot_sha256": digest(snapshot),
                    "scans": scans.scans,
                    "resolution": result.static_resolution.model_dump(mode="json"),
                    "deployment_observations": len(result.deployment_observations),
                    "source_observations": len(result.source_static_observations),
                }
                if cached:
                    metadata["verified_phase3_scans"] = {
                        path: cached[entry["indexed_source_and_rules"]]
                        for path, entry in scans.scans.items()
                        if entry["indexed_source_and_rules"] in cached
                    }
                freeze(record, json.dumps(metadata, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
