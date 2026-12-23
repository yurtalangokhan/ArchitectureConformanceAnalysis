import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from archdrift.analysis.paired import attribute_changes, score_changes
from archdrift.experiments.paired import EvidenceFiles, PairedCase, audit_suite
from archdrift.experiments.paired_reporting import run_paired_suite
from archdrift.experiments.runner import (
    ExperimentConsistencyError,
    NonRuntimeEvidenceConfig,
    RuntimeEvidenceConfig,
    load_case_definition,
    load_ground_truth,
    reconstruct_evidence,
)
from archdrift.model.graph import RelationType

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "cases/real/astronomy-shop/AS-M01.yaml"
EDGE = ("checkout", RelationType.CALLS, "recommendation")


def _trace(path: Path, target: str) -> None:
    span = {
        "traceId": path.stem,
        "spanId": "1",
        "kind": "SPAN_KIND_CLIENT",
        "name": "outgoing",
        "attributes": [{"key": "service.peer.name", "value": {"stringValue": target}}],
    }
    resource = {"attributes": [{"key": "service.name", "value": {"stringValue": "checkout"}}]}
    document = {"resourceSpans": [{"resource": resource, "scopeSpans": [{"spans": [span]}]}]}
    path.write_text(json.dumps(document), encoding="utf-8")


def test_legacy_baseline_only_edge_never_enters_mutant(tmp_path: Path) -> None:
    _trace(tmp_path / "baseline.otlp.json", "recommendation")
    _trace(tmp_path / "mutant.otlp.json", "payment")
    case = load_case_definition(CASE).model_copy(
        update={
            "non_runtime": NonRuntimeEvidenceConfig(),
            "runtime": RuntimeEvidenceConfig(otlp_files=("mutant.otlp.json", "baseline.otlp.json")),
        }
    )
    before = reconstruct_evidence(tmp_path, case, role="baseline")
    after = reconstruct_evidence(tmp_path, case, role="mutant")
    assert EDGE in before.runtime.graph.relation_identities
    assert EDGE not in after.fused.graph.relation_identities
    assert after.runtime.graph.relation_identities == {("checkout", RelationType.CALLS, "payment")}
    assert "payment" not in before.fused.graph.node_ids
    assert not before.non_runtime.graph.nodes
    assert not after.non_runtime.graph.nodes
    # Disappearance from a trace is diagnostic only.
    truth = load_ground_truth(ROOT, case)
    changes = attribute_changes(before.runtime, after.runtime, truth.contracts)
    assert changes.relations_no_longer_observed == (EDGE,)
    assert changes.uncertain_resolution == ("AS-C001",)
    assert not changes.resolved_declarations
    metrics = score_changes(before.runtime, after.runtime, changes, truth.oracle)
    assert metrics is not None and not metrics.detected
    assert metrics.relations.false_positive == 1


def test_overlapping_evidence_roles_rejected() -> None:
    before = EvidenceFiles(trace="a", snapshot="b", execution="c")
    after = EvidenceFiles(trace="a", snapshot="d", execution="e")
    with pytest.raises(ValidationError, match="Overlapping"):
        PairedCase(case_file="case.yaml", baseline=before, mutant=after)
    with pytest.raises(ValidationError, match="Baseline capture"):
        RuntimeEvidenceConfig(otlp_files=("a",), baseline_otlp_files=("a",))


def test_mutant_snapshot_cannot_substitute_for_baseline() -> None:
    case = load_case_definition(CASE)
    with pytest.raises(ExperimentConsistencyError, match="variant"):
        reconstruct_evidence(
            ROOT,
            case.model_copy(update={"baseline_non_runtime": case.non_runtime}),
            role="baseline",
        )


def test_pre_existing_oracle_target_is_not_detected() -> None:
    case = load_case_definition(CASE)
    truth = load_ground_truth(ROOT, case)
    observed = reconstruct_evidence(ROOT, case).runtime
    changes = attribute_changes(observed, observed, truth.contracts)
    assert changes.pre_existing == changes.persisting == ("AS-C001",)
    assert not changes.newly_observed
    metrics = score_changes(observed, observed, changes, truth.oracle)
    assert metrics is not None and not metrics.detected
    assert metrics.contracts.false_negative == 1
    assert metrics.contracts.predicted_positive_count == 0


def test_missing_baseline_is_unavailable_and_never_reference_filled() -> None:
    case = load_case_definition(CASE)
    truth = load_ground_truth(ROOT, case)
    before = reconstruct_evidence(ROOT, case, role="baseline")
    after = reconstruct_evidence(ROOT, case)
    assert before.non_runtime.graph.nodes == ()
    assert before.fused.graph.relation_identities == before.runtime.graph.relation_identities
    partial = attribute_changes(before.fused, after.fused, truth.contracts)
    assert not partial.comparable
    assert not partial.added_relations
    assert partial.uncertain_introduction == ("AS-C001",)
    assert score_changes(before.fused, after.fused, partial, truth.oracle) is None
    empty = reconstruct_evidence(ROOT, case.model_copy(update={"runtime": RuntimeEvidenceConfig()}))
    changes = attribute_changes(empty.runtime, after.runtime, truth.contracts)
    assert not changes.comparable
    assert not changes.newly_observed
    assert not changes.confirmed_new_declarations


def test_runtime_novelty_is_uncertain_even_if_endpoints_present() -> None:
    case = load_case_definition(ROOT / "cases/real/eshop/ES-M01.yaml")
    truth = load_ground_truth(ROOT, case)
    before = reconstruct_evidence(ROOT, case, role="baseline").runtime
    after = reconstruct_evidence(ROOT, case).runtime
    assert {"basket-api", "catalog-api"} <= before.graph.node_ids
    changes = attribute_changes(before, after, truth.contracts, matched_descriptors=True)
    assert changes.newly_observed == changes.uncertain_introduction == ("ES-C001",)
    assert not changes.confirmed_new_declarations
    metrics = score_changes(before, after, changes, truth.oracle)
    assert metrics is not None and metrics.detected and not metrics.confirmed
    assert metrics.confirmed_contracts.precision is None


def test_unavailable_snapshot_is_listed_without_dropping_case(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = "evidence/study/baseline-v1/teastore/observations.json"
    is_file = Path.is_file
    monkeypatch.setattr(Path, "is_file", lambda path: path != ROOT / missing and is_file(path))
    inventory, cases = audit_suite(ROOT)
    assert len(cases) == len(inventory.cases) == 16
    for audit, case in zip(inventory.cases, cases, strict=True):
        if case.system_id == "teastore":
            assert audit.missing == (missing,)
            assert audit.baseline_snapshot == "unavailable"
            assert not audit.matched_descriptors
            assert not case.baseline_non_runtime.observation_files
            assert case.non_runtime.observation_files
            assert case.runtime.baseline_otlp_files and case.runtime.otlp_files
        else:
            assert audit.matched_descriptors and not audit.missing


def test_declarations_require_verified_comparison_in_both_directions() -> None:
    case = load_case_definition(ROOT / "cases/real/eshop/ES-M02.yaml").model_copy(
        update={
            "baseline_non_runtime": NonRuntimeEvidenceConfig(
                observation_files=("evidence/study/baseline-v1/eshop/observations.json",)
            )
        }
    )
    truth = load_ground_truth(ROOT, case)
    before = reconstruct_evidence(ROOT, case, role="baseline").non_runtime
    after = reconstruct_evidence(ROOT, case).non_runtime
    assert attribute_changes(before, after, truth.contracts).uncertain_introduction == ("ES-C002",)
    changes = attribute_changes(before, after, truth.contracts, matched_descriptors=True)
    assert changes.confirmed_new_declarations == ("ES-C002",)
    reverse = attribute_changes(after, before, truth.contracts, matched_descriptors=True)
    assert reverse.resolved_declarations == ("ES-C002",)
    assert not reverse.uncertain_resolution


@pytest.mark.integration
def test_frozen_baseline_reanalysis(tmp_path: Path) -> None:
    run_paired_suite(ROOT, tmp_path)
    inventory = json.loads((tmp_path / "evidence-inventory.json").read_bytes())
    data = json.loads((tmp_path / "paired-mutation-results.json").read_bytes())
    assert len(data["results"]) == 3 * len(inventory["cases"]) == 48
    assert sorted(map(len, inventory["shared_baseline_traces"].values())) == [3, 5]
    assert all(not c["missing"] for c in inventory["cases"])
    assert all(c["mutant"]["patch_hash_in_record"] for c in inventory["cases"])
    for row in data["results"]:
        changes = row["changes"]
        assert changes["comparable"]
        if row["mutation_id"] in {"AS-M02", "AS-M03"} and row["mode"] != "NON_RUNTIME":
            assert changes["persisting"] == ["AS-C001"]
            assert "AS-C001" not in changes["newly_observed"]
            for role in ("baseline", "mutant"):
                support = row[role]["violation_evidence"]["AS-C001"]
                assert support and all(e["artifact"].endswith(role + ".otlp.json") for e in support)
        if row["mutation_id"] == "ES-M05" and row["mode"] == "FUSED":
            assert ["ordering-api", "PUBLISHES_TO", "eventbus"] in row["metrics"][
                "unexpected_relations"
            ]
            assert row["metrics"]["relations"]["false_positive"] == 1
    for mode, metrics in data["overall"].items():
        rows = [r for r in data["results"] if r["mode"] == mode]
        assert metrics["observed_matches"] == sum(r["metrics"]["detected"] for r in rows)
        assert metrics["contracts"]["expected"] == sum(len(r["expected_contracts"]) for r in rows)
        assert metrics["relations"]["predicted"] == sum(
            len(r["changes"]["added_relations"]) for r in rows
        )
    for path in tmp_path.iterdir():
        if path.name != "evidence-inventory.json":
            assert (
                path.read_bytes() == (ROOT / "results/study/baseline-v1" / path.name).read_bytes()
            )
