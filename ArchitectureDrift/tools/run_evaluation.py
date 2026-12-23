"""Replay the frozen corpus offline. Only --output performs new timing trials."""

import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import yaml
from audit_evaluation import inspect_inputs
from benchmark_evaluation import benchmark, expected_signatures, summarize_trials
from freeze_acquisition import ROOT
from report_evaluation import read, render

from archdrift.experiments.acquisition import sha
from archdrift.experiments.ecac import METHODS
from archdrift.experiments.evaluation import DESIGN, REPORT, Row, fingerprint
from archdrift.experiments.evaluation_replay import document, replay

ARCHIVE = ROOT / REPORT
OPERATIONAL = ("environment.json", "performance.csv", "performance-summary.csv", "performance.md")


def implementation() -> dict[str, str]:
    files = [
        ROOT / "pyproject.toml",
        *(ROOT / "src/archdrift").rglob("*.py"),
        *(
            ROOT / "tools" / f"{action}_evaluation.py"
            for action in ("run", "audit", "benchmark", "report")
        ),
        *(
            ROOT / "tools" / f"{name}.py"
            for name in ("freeze_acquisition", "freeze_supplement", "run_teastore_runtime")
        ),
    ]
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for p in files
    }


def hashes(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p != folder / "manifest.json"
    }


def readme(section: str, update: bool) -> None:
    path = ROOT / "README.md"
    current = path.read_bytes()
    text = current.decode("utf-8").replace("\r\n", "\n")
    start, end = "<!-- evaluation:start -->", "<!-- evaluation:end -->"
    if start in text:
        result = text[: text.index(start)] + section + text[text.index(end) + len(end) :]
    else:
        pos = text.index("## Acquisition and validation")
        result = text[:pos] + section + "\n\n" + text[pos:]
    if update:
        path.write_text(result, encoding="utf-8", newline="\r\n" if b"\r\n" in current else "\n")
    elif result != text:
        raise ValueError("README differs from the calculated paired evaluation summary")


def build(out: Path, *, archived: bool = False, update: bool = False) -> Row:
    plan = yaml.safe_load((ROOT / DESIGN / "protocol.yaml").read_bytes())
    repetitions = plan["benchmark"]["repetitions"]
    retention = plan["retention"]
    if (
        plan["methods"] != list(METHODS)
        or plan["intent"] != "STRUCTURAL"
        or retention["percentages"] != [100, 75, 50, 25]
        or len(set(retention["seeds"])) != 5
        or repetitions != 3
    ):
        raise ValueError("Unexpected protocol for paired evaluation v1")
    pairs, captures = inspect_inputs(out)
    rows = replay(ROOT, out, pairs, captures, retention)
    signatures = expected_signatures(rows)
    if archived:
        for name in ("performance.csv", "environment.json"):
            shutil.copyfile(ARCHIVE / name, out / name)
    else:
        benchmark(out, repetitions, signatures)
    trials: list[Row] = []
    stable = []
    for index, r in enumerate(read(out, "performance")):
        trial, position = divmod(index, len(METHODS))
        expected = (METHODS if trial % 2 == 0 else METHODS[::-1])[position]
        if (
            int(r["trial"]) != trial + 1
            or int(r["sequence"]) != index + 1
            or r["method"] != expected
            or r["signature"] != signatures[expected]
        ):
            raise ValueError(f"Unmatched trial {index + 1}")
        trials.append(
            {
                k: float(v) if k.endswith("_ms") else int(v) if k == "peak_rss_bytes" else v
                for k, v in r.items()
            }
        )
        stable.append(
            {
                k: v
                for k, v in r.items()
                if not k.endswith("_ms") and k not in ("peak_rss_bytes", "trial", "sequence")
            }
        )
    if len(trials) != repetitions * len(METHODS) or any(
        record != stable[METHODS.index(record["method"])] for record in stable
    ):
        raise ValueError("Missing trials or unstable replay")
    if archived:
        summarize_trials(out, trials)
    section = render(ROOT, out)
    artifacts = hashes(out)
    substantive = {k: v for k, v in artifacts.items() if k not in OPERATIONAL}
    manifest: Row = dict(
        release=REPORT.name,
        suite=plan["suite"],
        protocol=(DESIGN / "protocol.yaml").as_posix(),
        design=hashes(ROOT / DESIGN),
        implementation_lf_sha256=implementation(),
        input_hashes="input-hashes.json",
        artifacts_sha256=artifacts,
        method_signatures=signatures,
        benchmark_invariants=stable[: len(METHODS)],
        operational_artifacts=OPERATIONAL,
        digest_scope="SHA-256 over canonical JSON of non-operational file digests and "
        "ordered trials without time and peak RSS. All artifact hashes cover raw bytes. "
        "Implementation hashes normalize CRLF to LF.",
        substantive_sha256=fingerprint([substantive, stable]),
        verify=r".\.venv\Scripts\python.exe tools/run_evaluation.py --verify",
        remeasure=r".\.venv\Scripts\python.exe tools/run_evaluation.py "
        "--output workspaces/evaluation-reproduction",
    )
    document(out / "manifest.json", manifest)
    if archived or update:
        readme(section, update)
    return manifest


def verify() -> None:
    frozen = json.loads((ARCHIVE / "manifest.json").read_bytes())
    for label, actual in (
        ("design", hashes(ROOT / DESIGN)),
        ("implementation_lf_sha256", implementation()),
        ("artifacts_sha256", hashes(ARCHIVE)),
        (
            "inputs",
            {k: sha(ROOT / k) for k in json.loads((ARCHIVE / "input-hashes.json").read_bytes())},
        ),
    ):
        expected = (
            frozen[label]
            if label != "inputs"
            else json.loads((ARCHIVE / "input-hashes.json").read_bytes())
        )
        if actual != expected:
            changed = sorted(
                k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k)
            )
            raise ValueError(f"Changed {label} files {changed}")
    scratch = ROOT / "workspaces"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as folder:
        out = Path(folder)
        build(out, archived=True)
        if sha(out / "manifest.json") != sha(ARCHIVE / "manifest.json"):
            raise ValueError("Offline replay failed to reproduce the complete release")
    print("Verified offline", frozen["substantive_sha256"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="New directory for replay and timing trials")
    mode.add_argument("--verify", action="store_true", help="Reproduce archived results")
    parser.add_argument("--update-readme", action="store_true")
    args = parser.parse_args()
    if args.verify:
        if args.update_readme:
            parser.error("--verify is read-only")
        verify()
        return
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    manifest = build(out, update=args.update_readme)
    if out != ARCHIVE and (ARCHIVE / "manifest.json").exists():
        frozen = json.loads((ARCHIVE / "manifest.json").read_bytes())
        if manifest["substantive_sha256"] != frozen["substantive_sha256"]:
            raise ValueError("Substantive results differ from the archived release")
    print("Substantive digest", manifest["substantive_sha256"])


if __name__ == "__main__":
    main()
