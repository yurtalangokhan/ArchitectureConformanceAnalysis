"""Run the offline Phase 6 evaluation without acquiring evidence or overwriting a release."""

import argparse
import hashlib
import json
import tempfile
import tomllib
from pathlib import Path

import yaml
from phase6_evaluation import controls, replay
from phase6_metrics import comparisons, intent_outputs, label_and_detect, performance, utility
from phase6_pins import DESIGN, PRIOR, REPORT, ROOT
from phase6_report import render
from phase6_review import prepare
from run_jss_phase5 import hashes, implementation

from archdrift.experiments.phase4 import sha
from archdrift.experiments.phase5 import DESIGN as PREVIOUS_DESIGN
from archdrift.experiments.phase5 import fingerprint, roster
from archdrift.experiments.phase5_replay import document, table

ARCHIVE = ROOT / REPORT


def check_files(files: dict[str, str]) -> None:
    for name, digest in files.items():
        if sha(ROOT / name) != digest:
            raise ValueError(f"Changed input {name}")


def inspect_inputs() -> dict[str, str]:
    locked: dict[str, str] = json.loads((ROOT / DESIGN / "inputs.json").read_bytes())
    check_files(locked)
    previous = json.loads((ROOT / PRIOR / "manifest.json").read_bytes())
    if (
        hashes(ROOT / PRIOR) != previous["artifacts_sha256"]
        or implementation() != previous["implementation_lf_sha256"]
        or hashes(ROOT / PREVIOUS_DESIGN) != previous["design"]
    ):
        raise ValueError("Changed Phase 5 package")
    inputs = json.loads((ROOT / PRIOR / "input-hashes.json").read_bytes())
    check_files(inputs)
    return {
        **locked,
        **inputs,
        **{(PRIOR / name).as_posix(): v for name, v in previous["artifacts_sha256"].items()},
    }


def build(out: Path) -> None:
    frozen = inspect_inputs()
    plan = yaml.safe_load((ROOT / DESIGN / "protocol.yaml").read_bytes())
    pairs = roster(ROOT)
    print(f"Replaying {len(pairs)} paired cases from verified inputs", flush=True)
    rows, records = replay(out, pairs)
    label_and_detect(rows, pairs)
    comparisons(out, rows)
    metrics = performance(out, rows, records)
    utility(out, plan, metrics)
    intent_outputs(out, rows, records)
    table(out / "certificate-controls.csv", controls())
    prepare(out)
    render(out, plan)
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    document(
        out / "zenodo-metadata.json",
        dict(
            title="Evidence-Completeness-Aware Architecture Conformance for Microservice Systems "
            "— Phase 6 replication package",
            upload_type="software",
            version=REPORT.name,
            creators=project["authors"],
            description="Offline paired replay, scoped declaration inventories, abstention "
            "comparisons and reproducibility records. See per-subject license notices.",
            keywords=[
                "architecture conformance",
                "microservices",
                "evidence completeness",
                "replication",
            ],
            license="mit",
        ),
    )
    (out / "zenodo-release.md").write_bytes((ROOT / DESIGN / "zenodo-release.md").read_bytes())
    document(out / "input-hashes.json", frozen)
    code = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for p in [Path(__file__).resolve(), *(ROOT / "tools").glob("phase6_*.py")]
    }
    # The Phase 5 report writer supplies common table rendering and is locked by its manifest.
    artifacts = hashes(out)
    document(
        out / "manifest.json",
        dict(
            release=REPORT.name,
            parent=plan["parent"],
            inputs="input-hashes.json",
            design_sha256=hashes(ROOT / DESIGN),
            code_lf_sha256=code,
            artifacts_sha256=artifacts,
            algorithm="SHA-256 over raw bytes except CRLF to LF for code. Canonical sorted JSON "
            "of output digests excludes this manifest. No timestamps or host-specific paths added.",
            digest=fingerprint(artifacts),
            replay="python tools/run_jss_phase6.py --verify",
            dependencies="Phase 5 environment.json and pyproject.toml. No additional packages.",
        ),
    )
    print("Output digest", fingerprint(artifacts), flush=True)


def compare(out: Path) -> None:
    if sha(out / "manifest.json") != sha(ARCHIVE / "manifest.json") or hashes(out) != hashes(
        ARCHIVE
    ):
        raise ValueError("Phase 6 release differs from independent replay")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="New directory for independent replay")
    mode.add_argument("--verify", action="store_true", help="Rebuild and compare all artifacts")
    args = parser.parse_args()
    if args.verify or (not args.output and ARCHIVE.exists()):
        published = json.loads((ARCHIVE / "manifest.json").read_bytes())
        if hashes(ARCHIVE) != published["artifacts_sha256"]:
            raise ValueError("Damaged release")
        scratch = ROOT / "workspaces"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as temporary:
            build(Path(temporary))
            compare(Path(temporary))
        print("Verified Phase 6 offline")
    else:
        target = args.output.resolve() if args.output else ARCHIVE
        target.mkdir(parents=True, exist_ok=False)
        build(target)
        if target != ARCHIVE and ARCHIVE.exists():
            compare(target)


if __name__ == "__main__":
    main()
