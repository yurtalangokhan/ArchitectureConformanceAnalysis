"""Regression checks for the acquisition safety boundary and evidence roles."""

import csv
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from archdrift.experiments.acquisition import (
    DESIGN,
    PROTOCOL,
    REPORT,
    TRACE,
    check_pair,
    check_snapshot,
    check_workload,
    sha,
    spans,
    verify_execution,
    verify_inputs,
)
from archdrift.experiments.corpus import COUNTS, extension_ids
from archdrift.experiments.paired import LOCK
from archdrift.experiments.runner import load_case_definition
from archdrift.experiments.subjects import load_subject_lock
from archdrift.experiments.suite import load_suite_definition

ROOT = Path(__file__).resolve().parents[1]


def test_collector_checkout_preserves_capture_hash_on_lf_hosts(tmp_path: Path) -> None:
    """Start with the normalized Git blob, independent of the developer's checkout."""
    collector = Path("runtime/astronomy/otelcol-capture.yml")
    (tmp_path / ".gitattributes").write_bytes((ROOT / ".gitattributes").read_bytes())
    (tmp_path / collector).parent.mkdir(parents=True)
    (tmp_path / collector).write_bytes((ROOT / collector).read_bytes().replace(b"\r\n", b"\n"))
    git = ["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf"]
    subprocess.run([*git, "init", "--quiet"], cwd=tmp_path, check=True)
    subprocess.run([*git, "add", "--", collector.as_posix()], cwd=tmp_path, check=True)
    subprocess.run(
        [*git, "checkout-index", "--prefix=checkout/", "--", collector.as_posix()],
        cwd=tmp_path,
        check=True,
    )
    captures = ROOT / "evidence/study/acquisition-v1/astronomy-shop/runtime"
    expected = {
        json.loads(path.read_bytes())["collector_sha256"]
        for path in captures.rglob("execution.json")
    }
    assert {sha(tmp_path / "checkout" / collector)} == expected


def test_only_new_interventions_and_all_offline_controls() -> None:
    assert verify_inputs(ROOT)
    plan = yaml.safe_load((ROOT / PROTOCOL).read_bytes())
    selected = {mid for group in plan["profiles"].values() for mid in group}
    assert selected == {mid for system in COUNTS for mid in extension_ids(ROOT, system)}
    for subject in load_subject_lock(ROOT / LOCK).subjects:
        for variant in ("baseline", "benign", *extension_ids(ROOT, subject.id)):
            check_snapshot(ROOT, subject.id, variant, subject.commit)


def test_workload_variation_is_not_interchangeable_with_standard() -> None:
    steps = [
        {"action": s, "status": 200, "path": "/" + s}
        for s in ("login", "product", "recommend", "profile")
    ]
    record = {"workload": steps, "execution_valid": True}
    check_workload("teastore", "tea", record, "")
    with pytest.raises(ValueError, match="workload"):
        check_workload("teastore", "tea-extra", record, "")
    steps.insert(1, steps[1])
    check_workload("teastore", "tea-extra", record, "")
    with pytest.raises(ValueError, match="workload"):
        check_workload("teastore", "tea", record, "")
    steps[2]["status"] = 500
    with pytest.raises(ValueError, match="workload"):
        check_workload("teastore", "tea-extra", record, "")


@pytest.mark.parametrize("field", ["commit", "environment", "profile", "protocol_sha256", "role"])
def test_only_compatible_baselines_can_be_shared(field: str) -> None:
    start = {
        "system": "teastore",
        "commit": "commit",
        "protocol_sha256": "hash",
        "profile": "tea",
        "environment": {},
        "mutation": "TS-M06",
        "role": "baseline",
    }
    mutant = {**start, "role": "mutant", "baseline_sha256": "trace"}
    record = {"inputs_sha256": {"image": "war"}, "trace_sha256": "trace"}
    check_pair(mutant, start, record, record)
    with pytest.raises(ValueError, match="Incompatible"):
        check_pair(mutant, {**start, field: "other"}, record, record)
    with pytest.raises(ValueError, match="Unexpected change"):
        check_pair(mutant, start, {"inputs_sha256": {"image": "unexpected"}}, record)


@pytest.mark.integration
@pytest.mark.skipif(not (ROOT / REPORT / "hashes.json").exists(), reason="Evidence is not frozen")
def test_frozen_master_and_independent_slots() -> None:
    for path, digest in json.loads((ROOT / REPORT / "hashes.json").read_bytes()).items():
        assert sha(ROOT / path) == digest
    with (ROOT / REPORT / "inventory.csv").open(encoding="utf-8") as stream:
        inventory = list(csv.DictReader(stream))
    assert len({row["mutation"] for row in inventory}) == len(inventory) == 32
    assert sum(row["status"] == "historical" for row in inventory) == 16
    suite = load_suite_definition(ROOT / DESIGN / "master-suite.yaml")
    assert set(suite.cases) == {row["case"] for row in inventory if row["case"]}
    variants = set()
    for path in suite.cases:
        case = load_case_definition(ROOT / path)
        assert case.variant not in variants
        variants.add(case.variant)
        assert len(case.runtime.otlp_files) == len(case.runtime.baseline_otlp_files) == 1
        assert case.runtime.otlp_files != case.runtime.baseline_otlp_files
        assert case.non_runtime.observation_files != case.baseline_non_runtime.observation_files
    seen: set[tuple[str, str]] = set()
    slots = set()
    for row in json.loads((ROOT / REPORT / "attempts.json").read_bytes()):
        if not row["outcome"]["valid"]:
            assert row["exclusion"]
            continue
        start = row["start"]
        slot = (start["profile"], start["mutation"], start["run"])
        assert slot not in slots
        slots.add(slot)
        folder = ROOT / row["path"]
        verify_execution(ROOT, folder, start, row["outcome"]["hashes"])
        ids = spans(folder / TRACE)
        assert not ids & seen
        seen.update(ids)
    assert {mid for _, mid, n in slots if n == 1} == {
        row["mutation"] for row in inventory if row["status"] == "verified fresh"
    }
