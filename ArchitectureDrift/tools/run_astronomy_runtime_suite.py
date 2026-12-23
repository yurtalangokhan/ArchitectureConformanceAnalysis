from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from archdrift.experiments.astronomy_runtime_profile import (
    AstronomyRuntimeProfile,
    astronomy_runtime_profiles,
)
from archdrift.experiments.capture_review import validate_capture
from archdrift.experiments.corpus import extension_ids
from archdrift.experiments.runtime_execution import (
    RuntimeExecutionRecord,
    RuntimeVariant,
)
from archdrift.experiments.subjects import load_subject_lock

SYSTEM_ID = "astronomy-shop"


@dataclass(
    frozen=True,
    slots=True,
)
class RuntimeArtifactPaths:
    raw_trace: Path
    normalized_trace: Path
    execution_record: Path


@dataclass(
    frozen=True,
    slots=True,
)
class RuntimeArtifactStatus:
    complete: bool
    reason: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Resume the Astronomy Shop runtime experiment suite "
            "without rerunning completed executions."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Inspect runtime artifacts and report which executions "
            "would run without starting Docker."
        ),
    )

    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
    )

    return parser.parse_args()


def artifact_paths(
    *,
    project_root: Path,
    mutation_id: str,
    variant: RuntimeVariant,
) -> RuntimeArtifactPaths:
    output_directory = (
        project_root
        / "results"
        / "runtime"
        / "raw"
        / SYSTEM_ID
        / mutation_id
        / variant.value
    )

    return RuntimeArtifactPaths(
        raw_trace=(
            output_directory
            / "traces.otlp.jsonl"
        ),
        normalized_trace=(
            output_directory
            / "traces.otlp.json"
        ),
        execution_record=(
            project_root
            / "results"
            / "runtime"
            / "records"
            / SYSTEM_ID
            / mutation_id
            / f"{variant.value}.json"
        ),
    )


def inspect_execution(
    *,
    project_root: Path,
    profile: AstronomyRuntimeProfile,
    variant: RuntimeVariant,
) -> RuntimeArtifactStatus:
    paths = artifact_paths(
        project_root=project_root,
        mutation_id=profile.mutation_id,
        variant=variant,
    )

    if not paths.raw_trace.is_file() or not paths.raw_trace.stat().st_size:
        return RuntimeArtifactStatus(False, "Missing raw OTLP capture")
    try:
        digest = validate_capture(paths.normalized_trace, "checkout")
        completion = json.loads(paths.normalized_trace.with_name("execution.json").read_bytes())
        prepared = RuntimeExecutionRecord.model_validate_json(paths.execution_record.read_bytes())
        lock = load_subject_lock(project_root / "cases/subjects.lock.yaml")
        (pin,) = (s.commit for s in lock.subjects if s.id == SYSTEM_ID)
        raw_digest = hashlib.sha256(paths.raw_trace.read_bytes()).hexdigest()
        patch = project_root / "mutations/patches" / SYSTEM_ID / f"{profile.mutation_id}.patch"
        expected_patch = (
            hashlib.sha256(patch.read_bytes()).hexdigest()
            if variant == RuntimeVariant.MUTANT else None
        )
        if (
            completion["execution_valid"] is not True
            or completion["workload"]["passed"] is not True
            or completion["workload"]["scenario"] != profile.workload.value
            or completion["trace_sha256"] != digest
            or completion["raw_trace_sha256"] != raw_digest
            or prepared.system_id != SYSTEM_ID or prepared.baseline_commit != pin
            or prepared.patch_sha256 != expected_patch
            or prepared.mutation_id != profile.mutation_id or prepared.variant != variant
            or any(completion[k] != v for k, v in prepared.model_dump(mode="json").items())
        ):
            return RuntimeArtifactStatus(False, "Workload or trace provenance mismatch")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        return RuntimeArtifactStatus(False, str(exc))
    return RuntimeArtifactStatus(True, "Workload and capture verified")


def run_execution(
    *,
    project_root: Path,
    profile: AstronomyRuntimeProfile,
    variant: RuntimeVariant,
) -> None:
    command = [
        sys.executable,
        "tools/run_astronomy_runtime.py",
        "--mutation",
        profile.mutation_id,
        "--variant",
        variant.value,
    ]

    if variant is RuntimeVariant.MUTANT:
        command.append(
            "--replace-mutant"
        )

    print()
    print("=" * 80)
    print(
        "[RUN] "
        f"{profile.mutation_id} / "
        f"{variant.value}"
    )
    print("=" * 80)

    process = subprocess.run(
        command,
        cwd=project_root,
        check=False,
    )

    if process.returncode != 0:
        raise SystemExit(
            "Runtime suite failed: "
            f"{profile.mutation_id}/"
            f"{variant.value}"
        )


def main() -> int:
    args = parse_args()

    project_root = (
        args.project_root.resolve()
    )

    skipped = 0
    executed = 0

    profiles = (
        astronomy_runtime_profiles()
    )

    fresh = extension_ids(project_root, SYSTEM_ID)
    for profile in profiles:
        if profile.mutation_id not in fresh:
            continue
        for variant in (
            RuntimeVariant.BASELINE,
            RuntimeVariant.MUTANT,
        ):
            status = inspect_execution(
                project_root=project_root,
                profile=profile,
                variant=variant,
            )

            execution_name = (
                f"{profile.mutation_id}/"
                f"{variant.value}"
            )

            if status.complete:
                skipped += 1

                print(
                    "[SKIP] "
                    f"{execution_name}: "
                    f"{status.reason}"
                )

                continue

            print(
                "[PENDING] "
                f"{execution_name}: "
                f"{status.reason}"
            )

            if args.dry_run:
                continue

            run_execution(
                project_root=project_root,
                profile=profile,
                variant=variant,
            )

            post_status = (
                inspect_execution(
                    project_root=project_root,
                    profile=profile,
                    variant=variant,
                )
            )

            if not post_status.complete:
                raise SystemExit(
                    "Execution completed but "
                    "artifact validation failed: "
                    f"{execution_name}: "
                    f"{post_status.reason}"
                )

            executed += 1

            print(
                "[OK] "
                f"{execution_name}: "
                f"{post_status.reason}"
            )

    print()
    print("=" * 80)

    if args.dry_run:
        print(
            "[DRY-RUN] Astronomy runtime "
            "artifact inventory completed."
        )
    else:
        print(
            "[OK] Astronomy runtime "
            "suite completed."
        )

    print(
        f"[SUMMARY] skipped={skipped} "
        f"executed={executed}"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
