"""Replay the completeness study offline without overwriting the archive."""

import argparse
import hashlib
import json
import tempfile
import tomllib
from pathlib import Path

import yaml
from completeness_evaluation import controls, replay
from completeness_metrics import comparisons, intent_outputs, label_and_detect, performance, utility
from completeness_pins import DESIGN, PRIOR, REPORT, ROOT
from completeness_report import render
from completeness_review import prepare
from run_evaluation import hashes, implementation

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import DESIGN as PREVIOUS_DESIGN
from archdrift.experiments.evaluation import fingerprint, roster
from archdrift.experiments.evaluation_replay import document, table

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
        raise ValueError("Changed paired evaluation package")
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
            "— completeness analysis replication package",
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
        for p in [Path(__file__).resolve(), *(ROOT / "tools").glob("completeness_*.py")]
    }
    # The parent manifest locks the shared table renderer.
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
            replay="python tools/run_completeness.py --verify",
            dependencies="Parent environment.json and pyproject.toml. No extra packages.",
        ),
    )
    print("Output digest", fingerprint(artifacts), flush=True)


def compare(out: Path) -> None:
    if sha(out / "manifest.json") != sha(ARCHIVE / "manifest.json") or hashes(out) != hashes(
        ARCHIVE
    ):
        raise ValueError("completeness analysis release differs from independent replay")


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
        print("Verified completeness analysis offline")
    else:
        target = args.output.resolve() if args.output else ARCHIVE
        target.mkdir(parents=True, exist_ok=False)
        build(target)
        if target != ARCHIVE and ARCHIVE.exists():
            compare(target)


if __name__ == "__main__":
    main()
