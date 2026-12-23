"""Offline checks for the locked roster, provenance, ablations and capture validation."""

import csv
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

import pytest

from archdrift.adapters.semgrep import SemgrepResultAdapter, SemgrepRunner
from archdrift.analysis.ecac import FAMILY, Intent
from archdrift.analysis.non_runtime import reconstruct_ablations
from archdrift.analysis.normalize import canonicalize_observation
from archdrift.analysis.static_resolution import StaticTargetResolver
from archdrift.experiments.ablation import SOURCE_ROOT, _expanded
from archdrift.experiments.ablation_reporting import run_ablations
from archdrift.experiments.astronomy_runtime_profile import require_astronomy_runtime_profile
from archdrift.experiments.capture_review import validate_capture, write_detector_outcome
from archdrift.experiments.corpus import (
    FREEZE,
    PROFILE,
    extension_ids,
    require_fresh_case,
    reviews,
    validate_plan,
)
from archdrift.experiments.evidence_snapshot import load_observation_snapshot
from archdrift.experiments.otlp_capture import OtlpCaptureError
from archdrift.experiments.paired import IMPLEMENTATIONS, LOCK, CaseAudit
from archdrift.experiments.subjects import load_subject_lock
from archdrift.model.evidence import EvidenceRecord, EvidenceType
from archdrift.model.graph import NodeType
from archdrift.model.mutation_implementation import load_mutation_implementation_manifest
from archdrift.model.source_static import SourcePathRule, StaticTargetResolutionBasis

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results/study/ablation-v1"
FULL = "Source+Deployment+Runtime"


def test_new_labels_are_separate_from_frozen_runtime_cases() -> None:
    extension = validate_plan(ROOT)
    assert Counter(t.oracle.system_id for t in extension.values()) == {
        "astronomy-shop": 5,
        "eshop": 6,
        "teastore": 5,
    }
    historical = load_mutation_implementation_manifest(ROOT / IMPLEMENTATIONS)
    assert len(historical.implementations) == 16
    for old in historical.implementations:
        assert old.mutation_id not in extension
        with pytest.raises(ValueError, match="Only new study"):
            require_fresh_case(ROOT, old.system_id, old.mutation_id)
    assert {
        mid for mid, t in extension.items() if t.mutation_delta.removed_relation_identities
    } == {
        "AS-M07",
        "ES-M06",
        "TS-M06",
    }
    assert extension["ES-M08"].mutant_conformance.violated_contract_ids == {"ES-C007", "ES-C008"}
    assert extension["TS-M08"].mutant_conformance.violated_contract_ids == {"TS-C007", "TS-C008"}
    review = reviews(ROOT)
    for mid in extension_ids(ROOT, "astronomy-shop"):
        profile = require_astronomy_runtime_profile(mid)
        assert profile.compose_mode == review[mid].compose
        assert profile.workload == review[mid].workload
        assert profile.expected_relation is None
        assert profile.mutant_runtime_expected is None


def test_mixed_support_is_filtered_and_unavailable_differs_from_zero() -> None:
    snapshot = load_observation_snapshot(ROOT / SOURCE_ROOT / "eshop/baseline/source.json")
    obs = snapshot.observations[0]
    extra = EvidenceRecord(type=EvidenceType.REPOSITORY_CONFIG, artifact="fixture")
    candidate = canonicalize_observation(
        obs.model_copy(update={"evidence": (*obs.evidence, extra)})
    )
    available = frozenset({Intent.POTENTIAL, Intent.DECLARED})
    views = list(
        reconstruct_ablations(
            system_id="eshop",
            variant="baseline",
            revision="test",
            candidates=(candidate,),
            available=available,
        )
    )
    assert len(views) == 7
    for view in views:
        if Intent.OBSERVED in view.families:
            assert view.reconstruction is None
            assert view.observations is None
            assert view.unavailable == (Intent.OBSERVED,)
        else:
            assert view.reconstruction is not None and view.observations == 1
            (support,) = view.reconstruction.relation_support
            assert {FAMILY[e.type] for e in support.evidence} == set(view.families)
    empty = next(
        reconstruct_ablations(
            system_id="eshop",
            variant="baseline",
            revision="test",
            candidates=(),
            available=available,
        )
    )
    assert empty.observations == 0 and empty.reconstruction is not None
    with pytest.raises(ValueError, match="provenance"):
        next(
            reconstruct_ablations(
                system_id="eshop",
                variant="baseline",
                revision="test",
                candidates=(candidate,),
                available=frozenset({Intent.POTENTIAL}),
            )
        )


def test_expanded_source_rejects_wrong_role_or_incomplete_scan(tmp_path: Path) -> None:
    audit = CaseAudit.model_validate(json.loads((REPORT / "inputs.json").read_bytes())["cases"][0])
    assert _expanded(tmp_path, audit, "baseline") is None
    folder = SOURCE_ROOT / audit.system_id / "baseline"
    for path in (FREEZE, PROFILE, folder / "source.json", folder / "acquisition.json"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, tmp_path / path)
    assert _expanded(tmp_path, audit, "baseline")
    path = tmp_path / folder / "acquisition.json"
    record = json.loads(path.read_bytes())
    path.write_text(json.dumps({**record, "variant": audit.mutation_id}), encoding="utf-8")
    with pytest.raises(ValueError, match="provenance"):
        _expanded(tmp_path, audit, "baseline")
    record["scans"].popitem()
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="provenance"):
        _expanded(tmp_path, audit, "baseline")


def test_valid_capture_survives_a_detector_miss(tmp_path: Path) -> None:
    trace = tmp_path / "traces.otlp.json"
    span = {"traceId": "f" * 32, "spanId": "a" * 16, "kind": 2, "name": "checkout"}
    resource = {"attributes": [{"key": "service.name", "value": {"stringValue": "checkout"}}]}
    data = {"resourceSpans": [{"resource": resource, "scopeSpans": [{"spans": [span]}]}]}
    trace.write_text(json.dumps(data), encoding="utf-8")
    digest = validate_capture(trace, "checkout")
    assert digest == hashlib.sha256(trace.read_bytes()).hexdigest()
    write_detector_outcome(ROOT, trace, "astronomy-shop", "AS-M08")
    result = json.loads((tmp_path / "detector.json").read_bytes())
    assert result["trace_sha256"] == digest and not result["checks"][0]["observed"]
    assert validate_capture(trace, "checkout") == digest
    with pytest.raises(OtlpCaptureError, match="No named span"):
        validate_capture(trace, "basket-api")
    span["traceId"] = "0" * 32
    trace.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(OtlpCaptureError, match="traceId"):
        validate_capture(trace, "checkout")


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("semgrep") is None, reason="Optional Semgrep CLI")
def test_java_pack_filters_non_calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEMGREP_SEND_METRICS", "off")
    monkeypatch.setenv("SEMGREP_ENABLE_VERSION_CHECK", "0")
    fixture = ROOT / "tests/fixtures/semgrep/Interaction.java"
    shutil.copyfile(fixture, tmp_path / fixture.name)
    output = SemgrepRunner().scan(
        subject_root=tmp_path,
        rules=ROOT / "rules/semgrep/packs/java-http.yaml",
        output=tmp_path / "scan.json",
    )
    findings = SemgrepResultAdapter().collect(output)
    assert [f.target_expression for f in findings] == [
        "Service.CATALOG",
        "Service.INVENTORY",
        '"http://orders:8080/status"',
    ]
    result = StaticTargetResolver().resolve(
        findings=findings,
        source_rules=(SourcePathRule(path_prefix=fixture.name, service_id="app"),),
        bindings=(),
        node_types=dict.fromkeys(("app", "catalog", "orders"), NodeType.SERVICE),
    )
    assert result.unresolved_count == 1
    assert [r.target_service_id for r in result.resolved] == ["catalog", "orders"]
    assert result.resolved[0].resolution_basis == StaticTargetResolutionBasis.SERVICE_ENUM


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.integration
def test_ablation_replay_preserves_roles_missing_inputs_and_misses(tmp_path: Path) -> None:
    run_ablations(ROOT, tmp_path)
    for name in ("ablations.md", "ablations.csv", "corpus.csv", "comparison.csv"):
        assert (tmp_path / name).read_bytes() == (REPORT / name).read_bytes()
    inputs = json.loads((tmp_path / "inputs.json").read_bytes())
    frozen = json.loads((REPORT / "inputs.json").read_bytes())
    assert inputs == {**frozen, "implementation_fingerprint": inputs["implementation_fingerprint"]}
    assert not inputs["unavailable"]
    roster = _read(tmp_path / "corpus.csv")
    pins = {s.id: s.commit for s in load_subject_lock(ROOT / LOCK).subjects}
    assert all(r["commit"] == pins[r["system"]] for r in roster)
    assert Counter(r["cohort"] for r in roster) == {"historical": 16, "planned": 16}
    pairs = _read(tmp_path / "ablations.csv")
    index = {(p["mutation"], p["profile"], p["view"]): p for p in pairs}
    assert len(index) == len(pairs) == 16 * 2 * 7
    assert {p["mutation"] for p in pairs} == {
        r["mutation"] for r in roster if r["cohort"] == "historical"
    }
    for (mid, profile, view), row in index.items():
        if mid.startswith("TS-") and profile == "original" and "Source" in view:
            assert row["baseline_unavailable"] == row["mutant_unavailable"] == "Source"
            assert row["comparable"] == "False" and not row["detected"]
        else:
            assert row["comparable"] == "True"
        if "Source" not in view:
            assert row == {**index[mid, "original", view], "profile": profile}
    full = [p for p in pairs if p["profile"] == "expanded-v1" and p["view"] == FULL]
    assert {r["mutation"] for r in full if r["detected"] == "False"} == {
        "AS-M04",
        "ES-M04",
        "TS-M04",
    }
    assert sum(r["confirmed_declaration"] == "True" for r in full) == 6
    assert index["AS-M02", "expanded-v1", FULL]["persisting"] == "AS-C001"
    assert (
        "ordering-api PUBLISHES_TO eventbus"
        in index["ES-M05", "expanded-v1", FULL]["unexpected_relations"]
    )
    comparison = _read(tmp_path / "comparison.csv")
    assert len(comparison) == 2 * 7 * 2
    for metric in comparison:
        assert int(metric["mutants"]) + int(metric["unavailable_mutants"]) == 16
        assert int(metric["total"]) == sum(
            int(metric[key])
            for key in (
                "definitive",
                "unknown_positive",
                "unknown_negative",
            )
        )
