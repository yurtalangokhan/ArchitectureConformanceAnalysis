"""Integrity checks for the frozen intervention roster and independent runtime evidence."""

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from archdrift.analysis.static_observation import static_interactions_to_observations
from archdrift.experiments.capture_review import validate_capture
from archdrift.experiments.corpus import (
    FREEZE,
    PROFILE,
    REVIEW,
    SUPPLEMENT_LOCK,
    SUPPLEMENT_PLAN,
    extension_ids,
    reviews,
    validate_plan,
)
from archdrift.experiments.evidence_snapshot import load_observation_snapshot
from archdrift.experiments.paired import LOCK
from archdrift.experiments.recorded_paths import recorded_id
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.subjects import load_subject_lock
from archdrift.model.source_static import StaticResolutionSet

DESIGN = Path("cases/study/acquisition-v1")
EVIDENCE = Path("evidence/study/acquisition-v1")
REPORT = Path("results/study/acquisition-v1")
SUPPLEMENT_EVIDENCE = Path("evidence/study/acquisition-v2")
SUPPLEMENT_REPORT = Path("results/study/acquisition-v2")
PROTOCOL = DESIGN / "protocol.yaml"
SERVICE = {"teastore": "webui", "eshop": "basket-api", "astronomy-shop": "checkout"}
TRACE = "traces.otlp.json"


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_inputs(root: Path) -> dict[str, str]:
    inputs: dict[str, str] = json.loads(
        (root / "results/study/ablation-v1/inputs.json").read_bytes()
    )["inputs"]
    for path, digest in inputs.items():
        if sha(root / path) != digest:
            raise ValueError(f"Changed historical input {path}")
    plan = yaml.safe_load((root / PROTOCOL).read_bytes())
    ids = [mid for group in plan["profiles"].values() for mid in group]
    if (
        len(ids) != 16
        or set(ids) != set(validate_plan(root))
        or set(plan["repetitions"]) != {"AS-M08", "ES-M08", "TS-M10"}
        or plan["total_per_selected_case"] != 3
    ):
        raise ValueError("Invalid acquisition roster")
    return inputs


def check_snapshot(root: Path, system: str, variant: str, pin: str) -> Path:
    supplement = (system, variant) == ("teastore", "TS-M11")
    folder = (SUPPLEMENT_EVIDENCE if supplement else EVIDENCE) / system / "non-runtime" / variant
    meta = json.loads((root / folder / "acquisition.json").read_bytes())
    path = folder / "observations.json"
    snapshot = load_observation_snapshot(root / path)
    profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=system)
    scans = meta["scans"]
    resolution = StaticResolutionSet.model_validate(meta["resolution"])
    for prefix, source in meta.get("verified_phase3_scans", {}).items():
        baseline = f"evidence/study/ablation-v1/{system}/baseline/acquisition.json"
        if source != recorded_id(baseline):
            raise ValueError("Unexpected source cache")
        original = json.loads((root / baseline).read_bytes())
        if original["commit"] != pin or original["scans"][prefix] != scans[prefix]:
            raise ValueError("Incompatible source scan")
    patch = (
        None
        if variant in ("baseline", "benign")
        else sha(root / "mutations/patches" / system / f"{variant}.patch")
    )
    if (
        snapshot.system_id != system
        or snapshot.variant != variant
        or meta["system_id"] != system
        or meta["variant"] != variant
        or meta["commit"] != pin
        or meta["patch_sha256"] != patch
        or meta["specifications_sha256"] != sha(root / (SUPPLEMENT_LOCK if supplement else FREEZE))
        or set(scans) != {s.path for s in profile.source_roots}
        or any(set(scans[s.path]["packs"]) != set(s.rule_packs) for s in profile.source_roots)
        or any(
            pack["files"] <= 0 or not pack["version"]
            for scan in scans.values()
            for pack in scan["packs"].values()
        )
        or snapshot.observations[meta["deployment_observations"] :]
        != static_interactions_to_observations(resolution.resolved)
        or len(snapshot.observations)
        != meta["deployment_observations"] + meta["source_observations"]
        or sha(root / path) != meta["snapshot_sha256"]
    ):
        raise ValueError(f"Invalid non-runtime evidence {path}")
    return path


def check_workload(system: str, profile: str, record: dict[str, Any], scenario: str) -> None:
    workload = record["workload"]
    if system == "teastore":
        actions = ["login", "product", "recommend", "profile"]
        if profile == "tea-extra":
            actions.insert(1, "product")
        passed = (
            [s["action"] for s in workload] == actions
            and all(200 <= s["status"] < 300 for s in workload)
            and all(s["path"].endswith("/" + s["action"]) for s in workload[1:])
        )
    else:
        passed = workload["passed"] is True and workload["scenario"] == scenario
    if record["execution_valid"] is not True or not passed:
        raise ValueError(f"Invalid {system} workload")


def spans(trace: Path) -> set[tuple[str, str]]:
    return {
        (s["traceId"], s["spanId"])
        for r in json.loads(trace.read_bytes())["resourceSpans"]
        for scope in r["scopeSpans"]
        for s in scope["spans"]
    }


def verify_execution(
    root: Path, folder: Path, start: dict[str, Any], hashes: dict[str, str]
) -> dict[str, Any]:
    """Validate a completed role using only operational records and raw service spans."""
    system, mid = start["system"], start["mutation"]
    profile = start["profile"]
    pins = {s.id: s.commit for s in load_subject_lock(root / LOCK).subjects}
    supplement = (system, mid) == ("teastore", "TS-M11")
    if not supplement and mid not in extension_ids(root, system):
        raise ValueError(f"Unexpected intervention {mid}")
    record: dict[str, Any] = json.loads((folder / "execution.json").read_bytes())
    patch = sha(root / "mutations/patches" / system / f"{mid}.patch")
    digest = validate_capture(folder / TRACE, SERVICE[system])
    if (
        start["protocol_sha256"] != sha(root / (SUPPLEMENT_PLAN if supplement else PROTOCOL))
        or record["system_id"] != system
        or record["mutation_id"] != mid
        or record["baseline_commit"] != pins[system]
        or start["commit"] != pins[system]
        or record["variant"] != start["role"]
        or start["role"] != ("mutant" if start["run"] else "baseline")
        or start["patch_sha256"] != (patch if start["run"] else None)
        or record.get("patch_sha256")
        != (patch if start["run"] or system != "astronomy-shop" else None)
        or digest != hashes[TRACE]
        or sha(folder / "execution.json") != hashes["execution.json"]
        or digest != (record.get("trace_sha256") or record["artifacts_sha256"][TRACE])
        or any(hashes[k] != v for k, v in record.get("artifacts_sha256", {}).items())
    ):
        raise ValueError(f"Execution provenance mismatch {folder}")
    check_workload(
        system,
        profile,
        record,
        reviews(root, SUPPLEMENT_PLAN if supplement else REVIEW)[mid].workload,
    )
    if supplement:
        variant = mid if start["run"] else "baseline"
        snapshot = check_snapshot(root, system, variant, pins[system])
        acquisition = json.loads((root / snapshot.with_name("acquisition.json")).read_bytes())
        if (
            profile != "tea"
            or start["run"] not in (0, 1)
            or record["descriptor_sha256"] != acquisition["descriptor_sha256"]
            or record["image_id"]
            != start["environment"]["images"]["archdrift-teastore-base:34b37f7"]
            or record["auth_addr"] != (["AUTH_ADDR=http://auth:8080"] if start["run"] else [])
        ):
            raise ValueError("Invalid TS-M11 deployment")
    if system == "teastore" and record["compose_sha256"] != hashes["compose.yaml"]:
        raise ValueError("Unverified TeaStore deployment")
    if system == "astronomy-shop" and (
        record["raw_trace_sha256"] != hashes["traces.otlp.jsonl"]
        or record["compose"] != reviews(root)[mid].compose
        or record["collector_sha256"] != sha(root / "runtime/astronomy/otelcol-capture.yml")
    ):
        raise ValueError("Unverified Astronomy deployment")
    return record


def check_pair(
    start: dict[str, Any],
    base_start: dict[str, Any],
    record: dict[str, Any],
    baseline: dict[str, Any],
) -> None:
    if (
        start["role"] != "mutant"
        or base_start["role"] != "baseline"
        or any(
            start[key] != base_start[key]
            for key in ("system", "commit", "protocol_sha256", "profile", "environment")
        )
        or start["baseline_sha256"]
        != (baseline.get("trace_sha256") or baseline["artifacts_sha256"][TRACE])
    ):
        raise ValueError("Incompatible baseline")
    if start["system"] == "teastore":
        if start["mutation"] == "TS-M11" and (
            base_start["mutation"] != start["mutation"]
            or record["other_bindings_sha256"] != baseline["other_bindings_sha256"]
        ):
            raise ValueError("Unexpected change in image environment")
        changed = {"TS-M07": "auth", "TS-M08": "image", "TS-M10": "recommender"}.get(
            start["mutation"]
        )
        old, new = baseline["inputs_sha256"], record["inputs_sha256"]
        if old.keys() != new.keys() or {k for k in old if old[k] != new[k]} != (
            {changed} if changed else set()
        ):
            raise ValueError("Unexpected change in TeaStore inputs")
    elif start["system"] == "eshop":
        if record["versions"] != baseline["versions"] or record["workload"] != baseline["workload"]:
            raise ValueError("Incompatible eShop activation")
    else:
        service = {"AS-M07": "frontend", "AS-M10": "accounting"}.get(start["mutation"])
        images, old_images = record["images"], baseline["images"]
        if (
            record["collector_sha256"] != baseline["collector_sha256"]
            or set(images) - set(old_images)
            or set(old_images) - set(images) - ({"ad"} if service == "frontend" else set())
            or any(
                images[k] != old_images[k]
                for k in images.keys() & old_images.keys()
                if k != service
            )
            or (service and images[service] == old_images[service])
        ):
            raise ValueError("Incompatible Astronomy images")
        mid = start["mutation"]
        if mid != "AS-M10":
            expected = {k: dict(v) for k, v in baseline["bindings"].items()}
            if mid == "AS-M07":
                del expected["frontend"]["AD_ADDR"]
            elif mid == "AS-M08":
                expected["checkout"]["QUOTE_ADDR"] = expected["shipping"]["QUOTE_ADDR"]
            elif mid == "AS-M09":
                expected["frontend-proxy"]["QUOTE_PORT"] = expected["shipping"][
                    "QUOTE_ADDR"
                ].rsplit(":", 1)[1]
            elif mid == "AS-M11":
                expected["recommendation"]["CURRENCY_ADDR"] = expected["checkout"]["CURRENCY_ADDR"]
            if record["bindings"] != expected:
                raise ValueError(f"Unexpected deployed configuration for {mid}")


def attempt_outcome(attempt: Path) -> dict[str, Any]:
    """Retain the runner exit separately if a diagnostic interrupted postprocessing."""
    original: dict[str, Any] = json.loads((attempt / "outcome.json").read_bytes())
    review = attempt / "review.json"
    if not review.exists():
        return original
    completed: dict[str, Any] = json.loads(review.read_bytes())
    start = json.loads((attempt / "start.json").read_bytes())
    if (
        original["valid"]
        or start["mutation"] != "AS-M10"
        or start["role"] != "baseline"
        or completed["runner_outcome"] != original
        or start["runner_sha256"] != sha(attempt / "runner.py.txt")
        or completed["events_sha256"] != sha(attempt / "docker-events.jsonl")
        or completed["log_sha256"] != sha(attempt / "run.log")
        or any(completed["hashes"][k] != v for k, v in original["hashes"].items())
    ):
        raise ValueError("Inconsistent offline completion")
    return completed
