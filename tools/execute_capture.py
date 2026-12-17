"""Run one frozen profile at a time. Never inspect detector outcomes when scheduling."""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from archdrift.experiments.acquisition import REPORT, attempt_outcome, sha, verify_inputs
from archdrift.experiments.corpus import SUPPLEMENT_PLAN, extension_ids, require_fresh_case, reviews
from archdrift.experiments.subjects import load_subject_lock

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "cases/study/acquisition-v1/protocol.yaml"
CONFIG = yaml.safe_load(PLAN.read_bytes())
LOCAL = ROOT / "results/runtime/acquisition-v1"
SYSTEMS = {"TS": "teastore", "ES": "eshop", "AS": "astronomy-shop"}
RUNNERS = {
    "TS": "run_teastore_runtime",
    "AS": "run_astronomy_runtime",
    "ES": "run_eshop_runtime_smoke",
}
IMAGES = [
    "archdrift-teastore-base:34b37f7",
    "archdrift-teastore-db:34b37f7",
    "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib:0.160.0",
]


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(data, indent=2, sort_keys=True) + "\n")


def now() -> str:
    return datetime.now(UTC).isoformat()


def wait_for_slot(raw: Path) -> None:
    """Serialize deployments across independent profile queues on a small host."""
    current = raw.parent / "start.json"
    if not current.exists():
        return
    deadline = time.monotonic() + 2 * CONFIG["time_limits_seconds"]["runtime"]
    while True:
        pending = [
            p
            for p in LOCAL.parent.glob("acquisition-v*/*/*/attempt-*/start.json")
            if not p.with_name("outcome.json").exists()
        ]
        if (
            not pending
            or min(pending, key=lambda p: (p.stat().st_mtime_ns, p.as_posix())) == current
        ):
            return
        if time.monotonic() > deadline:
            raise TimeoutError("Host still occupied by another profile")
        time.sleep(5)


def query(*args: str) -> str:
    return subprocess.check_output(args, timeout=60, text=True, encoding="utf-8").strip()


def environment(prefix: str) -> dict[str, Any]:
    info: dict[str, Any] = {
        "python": sys.version.split()[0],
        "git": query("git", "--version"),
        "docker": query(
            "docker", "version", "--format", "{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"
        ),
        "compose": query("docker", "compose", "version", "--short"),
    }
    if prefix == "TS":
        info["images"] = {
            img: query("docker", "image", "inspect", img, "--format", "{{.Id}}") for img in IMAGES
        }
        info["maven_java"] = query("mvn.cmd", "--version").replace(
            str(Path.home()), "<home>"
        ).splitlines()[:3]
        source = ROOT / "evidence/real/experiments/teastore/TS-M01/runtime/baseline.execution.json"
        hashes = json.loads((ROOT / "results/study/ablation-v1/inputs.json").read_bytes())["inputs"]
        if sha(source) != hashes[source.relative_to(ROOT).as_posix()]:
            raise ValueError("Changed TeaStore historical execution record")
        inputs = json.loads(source.read_bytes())["inputs_sha256"]
        for name in ("registry", "persistence", "auth", "image", "recommender", "webui"):
            service = f"tools.descartes.teastore.{name}"
            if (
                sha(ROOT / f"subjects/teastore/services/{service}/target/{service}.war")
                != inputs[name]
            ):
                raise ValueError(f"Unexpected TeaStore WAR for {name}")
        if sha(ROOT / "workspaces/tools/opentelemetry-javaagent-2.34.0.jar") != inputs["javaagent"]:
            raise ValueError("Changed agent")
    return info


def run(
    profile: str,
    mid: str,
    run_id: int,
    env: dict[str, Any],
    baseline: Path | None,
    retry: str | None,
) -> Path | None:
    prefix = mid[:2]
    system = SYSTEMS[prefix]
    role = "mutant" if run_id else "baseline"
    plan, local = PLAN, LOCAL
    if mid == "TS-M11":
        require_fresh_case(ROOT, system, mid)
        if profile != "tea" or run_id not in (0, 1):
            raise ValueError("Unexpected TS-M11 slot")
        plan = ROOT / SUPPLEMENT_PLAN
        local = LOCAL.with_name(plan.parent.name)
    elif mid not in extension_ids(ROOT, system):
        raise ValueError(mid)
    job = local / profile / (f"{mid}-{run_id}" if run_id else "baseline")
    patch = ROOT / f"mutations/patches/{system}/{mid}.patch"
    commit = next(
        s.commit
        for s in load_subject_lock(ROOT / "cases/subjects.lock.yaml").subjects
        if s.id == system
    )
    identity = {
        "profile": profile,
        "system": system,
        "mutation": mid,
        "role": role,
        "run": run_id,
        "commit": commit,
        "patch_sha256": sha(patch) if run_id else None,
        "protocol_sha256": sha(plan),
        "environment": env,
        "baseline": baseline.relative_to(ROOT).as_posix() if baseline else None,
        "baseline_sha256": sha(baseline / "traces.otlp.json") if baseline else None,
    }
    attempts = sorted(job.glob("attempt-*"))
    for prior in attempts:
        if not (prior / "outcome.json").exists():
            raise ValueError(f"Review interrupted attempt {prior}")
        outcome = attempt_outcome(prior)
        if outcome["valid"]:
            raw = prior / "raw"
            start = json.loads((prior / "start.json").read_bytes())
            if (
                any(start[k] != v for k, v in identity.items())
                or sha(prior / "run.log") != outcome["log_sha256"]
                or not {"execution.json", "traces.otlp.json"} <= outcome["hashes"].keys()
                or any(sha(raw / name) != digest for name, digest in outcome["hashes"].items())
            ):
                raise ValueError(f"Changed capture {prior}")
            return raw
    if attempts and not retry:
        return None
    attempt = job / f"attempt-{len(attempts) + 1:02d}"
    attempt.mkdir(parents=True, exist_ok=False)
    raw = attempt / "raw"
    tool = ROOT / "tools" / f"{RUNNERS[prefix]}.py"
    cmd = [
        sys.executable,
        "-u",
        str(tool),
        "--mutation",
        mid,
        "--variant",
        role,
        "--capture-dir",
        str(raw),
    ]
    if prefix == "TS":
        cmd += ["--base-image", IMAGES[0], "--db-image", IMAGES[1]]
        if profile == "tea-extra":
            cmd.append("--repeat-product")
    if prefix == "ES" and baseline:
        cmd += ["--baseline-dir", str(baseline)]
        if run_id > 1:
            cmd.append("--no-build")
    metadata = {
        **identity,
        "started": now(),
        "runner_sha256": sha(tool),
        "retry_reason": retry if attempts else None,
    }
    write(attempt / "start.json", metadata)
    print(now(), job.name, attempt.name, flush=True)
    reason = None
    try:
        wait_for_slot(raw)
        with (attempt / "run.log").open("xb") as stream:
            process = subprocess.run(
                cmd,
                stdout=stream,
                stderr=subprocess.STDOUT,
                cwd=ROOT,
                timeout=yaml.safe_load(plan.read_bytes())["time_limits_seconds"]["runtime"],
            )
        if process.returncode:
            reason = f"runner exit {process.returncode}"
        else:
            result = json.loads((raw / "execution.json").read_bytes())
            digest = result.get("trace_sha256") or result["artifacts_sha256"]["traces.otlp.json"]
            if (
                result["execution_valid"] is not True
                or result["baseline_commit"] != commit
                or result["variant"] != role
                or result["mutation_id"] != mid
                or result["system_id"] != system
                or sha(raw / "traces.otlp.json") != digest
                or (run_id and result["patch_sha256"] != sha(patch))
            ):
                reason = "Capture provenance mismatch"
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        reason = str(error)
    (attempt / "run.log").touch(exist_ok=True)
    hashes = {f.name: sha(f) for f in sorted(raw.glob("*")) if f.is_file()}
    write(
        attempt / "outcome.json",
        {
            "ended": now(),
            "valid": reason is None,
            "reason": reason,
            "hashes": hashes,
            "log_sha256": sha(attempt / "run.log"),
        },
    )
    print(now(), job.name, reason or "workload and capture passed", flush=True)
    return raw if reason is None else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=[*CONFIG["profiles"], "tea-extra"])
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--supplement", action="store_true", help="Only the TS-M11 pair")
    parser.add_argument("--retry", help="Document the resolved operational failure")
    args = parser.parse_args()
    if args.supplement:
        if args.profile != "tea":
            parser.error("The supplement uses only the tea profile")
        require_fresh_case(ROOT, "teastore", "TS-M11")
        for anchor in reviews(ROOT, SUPPLEMENT_PLAN)["TS-M11"].source_checks:
            if anchor.contains not in (ROOT / "subjects/teastore" / anchor.path).read_text(
                encoding="utf-8"
            ):
                raise ValueError(f"Source anchor mismatch in {anchor.path}")
    elif (ROOT / REPORT / "hashes.json").is_file():
        parser.error("acquisition has been frozen. Use freeze_acquisition.py --verify.")
    verify_inputs(ROOT)
    profile = args.profile
    config = yaml.safe_load((ROOT / SUPPLEMENT_PLAN).read_bytes()) if args.supplement else CONFIG
    cases = ["TS-M10"] if profile == "tea-extra" else config["profiles"][profile]
    prefix = cases[0][:2]
    if args.only and not set(args.only) <= set(cases):
        parser.error("Case outside this profile")
    os.environ["PATH"] = str(ROOT / "workspaces/tools/aspire") + os.pathsep + os.environ["PATH"]
    env = environment(prefix)
    baseline = run(profile, cases[0], 0, env, None, args.retry)
    if baseline is None:
        raise SystemExit("Baseline unavailable")
    failed = []
    for mid in cases:
        if args.only and mid not in args.only:
            continue
        indexes = [1]
        if profile == "tea-extra":
            indexes = [3]
        elif mid in config["repetitions"]:
            indexes = [1, 2] if mid == "TS-M10" else [1, 2, 3]
        for index in indexes:
            if run(profile, mid, index, env, baseline, args.retry) is None:
                failed.append(mid)
                break
    if failed:
        raise SystemExit(f"Review operational failures {failed}")


if __name__ == "__main__":
    main()
