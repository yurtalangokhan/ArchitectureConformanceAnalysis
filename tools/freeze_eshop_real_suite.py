from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from archdrift.experiments import run_suite, write_suite_reports

EXPECTED = {
    "ES-M01": (False, True, True),
    "ES-M02": (True, False, True),
    "ES-M03": (True, True, True),
    "ES-M04": (False, False, False),
    "ES-M05": (False, True, True),
}


def freeze(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Frozen artifact differs: {path}")
        return
    with path.open("xb") as output:
        output.write(content)


def freeze_case(root: Path, subject: str, mutation: str) -> str:
    capture_kind = "smoke" if subject == "eshop" else "raw"
    acquisition = root / "results" / "runtime" / capture_kind / subject / mutation
    evidence = Path("evidence/real/experiments") / subject / mutation
    runtime = evidence / "runtime"
    variants = ("baseline", "mutant")
    patch = root / "mutations" / "patches" / subject / f"{mutation}.patch"
    patch_sha256 = hashlib.sha256(patch.read_bytes()).hexdigest()
    trace_hashes: set[str] = set()
    files: dict[Path, bytes] = {}
    for variant in variants:
        run = acquisition / variant
        provenance = (run / "execution.json").read_bytes()
        record = json.loads(provenance)
        if (
            record["variant"] != variant or record["mutation_id"] != mutation
            or record["system_id"] != subject or record["patch_sha256"] != patch_sha256
        ):
            raise ValueError(f"Execution provenance does not match {subject} {mutation} {variant}")
        hashes = (
            record["artifacts_sha256"] if subject == "eshop"
            else {"traces.otlp.json": record["trace_sha256"]}
        )
        for name, digest in hashes.items():
            if hashlib.sha256((run / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Artifact hash mismatch: {run / name}")
        trace_hashes.add(hashes["traces.otlp.json"])
        files[root / runtime / f"{variant}.otlp.json"] = (run / "traces.otlp.json").read_bytes()
        files[root / runtime / f"{variant}.execution.json"] = provenance
    if len(trace_hashes) != len(variants):
        raise ValueError(f"Baseline and mutant share the same trace artifact for {mutation}")
    for path, content in files.items():
        freeze(path, content)

    document = yaml.safe_load((root / "cases" / subject / f"{mutation}.yaml").read_bytes())
    document.update(
        case_id=f"{subject}-real-{mutation}",
        non_runtime={
            "observation_files": [(evidence / "non-runtime" / "observations.json").as_posix()]
        },
        runtime={"otlp_files": [(runtime / f"{item}.otlp.json").as_posix() for item in variants]},
        provenance_files=[(runtime / f"{item}.execution.json").as_posix() for item in variants],
    )
    relative = Path("cases/real") / subject / f"{mutation}.yaml"
    freeze(root / relative, yaml.safe_dump(document, sort_keys=False).encode("utf-8"))
    return relative.as_posix()


def main() -> None:
    parser = argparse.ArgumentParser(description="Freeze and evaluate the acquired eShop cases.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--subject", choices=("eshop", "teastore"), default="eshop")
    parser.add_argument("--mutation")
    args = parser.parse_args()
    root = args.project_root.resolve()
    subject = args.subject
    expected = EXPECTED if subject == "eshop" else {
        mutation.replace("ES-", "TS-"): row for mutation, row in EXPECTED.items()
    }
    if args.mutation and args.mutation not in expected:
        parser.error(f"{args.mutation} is not a mutation for {subject}")
    mutations = (args.mutation,) if args.mutation else tuple(expected)
    cases = [freeze_case(root, subject, mutation) for mutation in mutations]
    suffix = f"-{args.mutation.lower()}" if args.mutation else ""
    label = "eShop" if subject == "eshop" else "TeaStore"
    purpose = (
        f"Empirical {label} {args.mutation} baseline and mutant acceptance."
        if args.mutation else f"Empirical {label} controlled mutation evaluation."
    )
    suite = Path(f"cases/real/{subject}{suffix}-suite.yaml")
    freeze(root / suite, yaml.safe_dump({
        "schema_version": "1.0",
        "suite_id": f"architecture-drift-{subject}-real{suffix}",
        "metadata": {"purpose": purpose},
        "cases": cases,
    }, sort_keys=False).encode("utf-8"))
    result = run_suite(project_root=root, suite_file=suite)
    for case in result.cases:
        row = case.result
        observed = (
            row.non_runtime_detected_expected_violation,
            row.runtime_detected_expected_violation,
            row.fused_detected_expected_violation,
        )
        if observed != expected[case.mutation_id]:
            raise ValueError(
                f"{case.mutation_id}: expected {expected[case.mutation_id]}, observed {observed}"
            )
        print(f"{case.mutation_id}: {observed}")
    output = root / "results/real-experiments" / subject
    if args.mutation:
        output /= args.mutation
    print(write_suite_reports(result=result, output_dir=output))


if __name__ == "__main__":
    main()
