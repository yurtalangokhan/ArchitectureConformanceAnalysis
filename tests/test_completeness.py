"""Check scoped completeness and agreement with the archived evaluators."""

import json
import sys
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

import pytest

from archdrift.analysis.ecac import Intent, Policy, Verdict, assess_contract, naive_union
from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import FULL, Pair, roster
from archdrift.model.contract import ForbiddenRelationContract, RequiredRelationContract
from archdrift.model.graph import RelationType

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from completeness_evaluation import (
    CLOSED,
    ECAC,
    NAIVE,
    PARTIAL,
    WITNESS,
    controls,
    coverage,
    read,
    witness_only_union,
)
from completeness_metrics import loss
from completeness_pins import PRIOR, REPORT
from completeness_report import only, pick
from completeness_review import TEMPLATE, agreement, packet, submissions
from completeness_scopes import aspire_inventory, authority, compose_inventory
from run_completeness import check_files, inspect_inputs

sys.path.pop(0)
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / REPORT


@pytest.fixture(scope="module")
def pairs() -> dict[str, Pair]:
    return {p.mid: p for p in roster(ROOT)}


def test_witness_only_preserves_support_and_missing_nodes(pairs: dict[str, Pair]) -> None:
    p = pairs["AS-M07"]
    a = authority(p.case.system_id, p.mid, p.pin, p.files("mutant")[0])
    graph = a.project()
    policy = a.policy()
    doc = p.truth.contracts
    original = naive_union(graph, doc, policy=policy)
    decisions = witness_only_union(graph, doc, policy=policy)
    assert any(d.reason == "NO_POSITIVE_WITNESS" for d in decisions)
    for legacy, new in zip(original, decisions, strict=True):
        if legacy.support or legacy.verdict == Verdict.UNKNOWN:
            assert legacy == new
        else:
            assert new.verdict == Verdict.UNKNOWN and not new.support
    empty = Policy(intent=Intent.OBSERVED, scope_id="no-traces")
    missing = witness_only_union(graph, doc, policy=empty)
    assert all(d.missing_nodes and d.verdict == Verdict.UNKNOWN for d in missing)


@pytest.mark.parametrize("mid", ["AS-M07", "ES-M06", "TS-M06"])
def test_role_authority_and_absence(mid: str, pairs: dict[str, Pair]) -> None:
    p = pairs[mid]
    c = p.truth.contracts.get_contract(next(iter(p.targets)))
    assert isinstance(c, RequiredRelationContract)
    src = p.case.system_id
    before = authority(src, "baseline", p.pin, p.files("baseline")[0])
    after = authority(src, mid, p.pin, p.files("mutant")[0])
    view = after.project()
    proofs = after.issue(view)
    contract = ForbiddenRelationContract(
        id="test", source=c.source, target=c.target, relation=c.relation
    )
    assert coverage(c, proofs)
    assert assess_contract(before.project(), c, policy=before.policy()).verdict == Verdict.SATISFIED
    assert assess_contract(view, c, policy=after.policy()).verdict == Verdict.UNKNOWN
    assert (
        assess_contract(view, contract, policy=after.policy(), completeness=proofs).verdict
        == Verdict.SATISFIED
    )
    decided = assess_contract(view, c, policy=after.policy(), completeness=proofs)
    assert decided.verdict == Verdict.VIOLATED and decided.reason == "REQUIRED_ABSENT"
    assert set(decided.support) <= {s.proof.fingerprint() for s in proofs}
    for policy in (
        before.policy(),
        Policy(intent=Intent.DECLARED, scope_id="whole"),
        Policy(intent=Intent.STRUCTURAL, scope_id=after.scope),
    ):
        assert (
            assess_contract(view, c, policy=policy, completeness=proofs).verdict == Verdict.UNKNOWN
        )
    with pytest.raises(ValueError, match="Scope"):
        after.issue(before.project())
    with pytest.raises(ValueError, match="mismatch"):
        authority(src, "baseline", p.pin, p.files("mutant")[0])
    with pytest.raises(ValueError, match="mismatch"):
        replace(after, inventory={}).issue(view)
    with pytest.raises(ValueError, match="mismatch"):
        replace(after, artifact=before.artifact).issue(view)


def test_narrow_inventory_cannot_close_other_selectors(pairs: dict[str, Pair]) -> None:
    p = pairs["TS-M08"]
    a = authority(p.case.system_id, p.mid, p.pin, p.files("mutant")[0])
    proofs = a.issue(a.project())
    assert not coverage(p.truth.contracts.get_contract("TS-C008"), proofs)
    assert not coverage(
        RequiredRelationContract(
            id="outside", source="image", target="other", relation=RelationType.CALLS
        ),
        proofs,
    )


@pytest.mark.parametrize(
    "body",
    [
        "environment: {B_ADDR: 'http://unknown:80'}",
        "environment: [B_ADDR]",
        "environment: [B_ADDR, B_ADDR]",
        "environment: {B_ADDR: x, B_ADDR: y}",
        "env_file: .env",
        "profiles: [dev]",
        "extends: another",
    ],
)
def test_compose_rejects_ambiguous_and_unresolved_slots(body: str) -> None:
    with pytest.raises(ValueError):
        compose_inventory(
            "services:\n  a:\n    " + body + "\n  b: {}\n", {"a": "SERVICE", "b": "SERVICE"}
        )


def test_unsupported_apphost_or_layer_cannot_certify() -> None:
    source = 'var a = builder.AddProject<Projects.A>("a")\n    .WithReference(b);'
    for text in (source, "if (flag)\n" + source, source.replace("(b)", "(find())")):
        with pytest.raises(ValueError):
            aspire_inventory(text, {"a": "SERVICE"})
    with pytest.raises(ValueError):
        compose_inventory(
            "services: {a: {}, b: {}}",
            {"a": "SERVICE", "b": "SERVICE"},
            overlay="services: {a: {environment: [B_ADDR]}}",
            defaults={"B_ADDR": "b:80"},
        )


def test_synthetic_conflicts_are_isolated_and_local() -> None:
    cases = controls()
    assert all(r["population"] == "synthetic" for r in cases)
    for r in cases:
        if r["fixture"] == "contradictory":
            assert r["conflict"] and r["verdict"] == Verdict.UNKNOWN
        if r["fixture"] == "complete":
            assert not r["conflict"] and r["verdict"] != Verdict.UNKNOWN
        if not r["present"] and r["fixture"] in ("unavailable", "mismatched"):
            assert r["verdict"] == Verdict.UNKNOWN


def test_frozen_verdict_agreement_and_primary_endpoints() -> None:
    comparisons = read(OUT / "method-agreement.csv")
    primary = pick(read(OUT / "risk-coverage.csv"), view=FULL)
    previous = pick(
        read(ROOT / PRIOR / "metrics.csv"), profile="expanded-v1", view=FULL, scope="all"
    )
    for role in ("baseline", "mutant"):
        subset = pick(
            comparisons, role=role, left=WITNESS, right=ECAC, intent="STRUCTURAL", stratum="all"
        )
        by_view = [r for r in subset if r["view"] != "stacked views"]
        assert len(by_view) == 7
        assert all(int(r["same"]) == int(r["decisions"]) == 173 for r in by_view)
        assert int(only(subset, view="stacked views")["same"]) == 1211
    for r in primary:
        old = only(previous, method=NAIVE if r["method"] == NAIVE else ECAC)
        assert r["mutations"] == old["available"] == "33"
        assert r["detected"] == old["detected"]
        for key in (
            "total",
            "definitive",
            "false_positive",
            "incorrect_satisfactions",
            "true_positive",
        ):
            assert r[key] == old[key]
        assert r["certified_absences"] == "0"
    assert {r["method"] for r in primary} == {NAIVE, ECAC, CLOSED, WITNESS}


def test_proof_inventory_and_outage() -> None:
    issued = read(OUT / "certificate-validation.csv")
    certs = [
        json.loads(s) for s in (OUT / "completeness-certificates.jsonl").read_bytes().splitlines()
    ]
    assert len(certs) == len(issued) == len({r["proof"] for r in issued})
    for r in certs:
        assert sha(ROOT / r["artifact"]) == r["sha256"]
        assert r["certificate"]["scope_id"] == r["scope"]
    impacts = read(OUT / "completeness-impact.csv")
    outage = only(impacts, method=PARTIAL, role="mutant", view="Bounded", population="all")
    assert outage["before"] == outage["after"]
    reviewed = only(
        impacts, method=CLOSED, role="mutant", view="Bounded", population="reviewed targets"
    )
    assert int(reviewed["changed_correct"]) == 3 and int(reviewed["changed_incorrect"]) == 0
    removals = read(OUT / "removal-analysis.csv")
    for intent, expected in [
        ("OBSERVED", "UNKNOWN"),
        ("POTENTIAL", "SATISFIED"),
        ("STRUCTURAL", "SATISFIED"),
        ("DECLARED", "UNKNOWN"),
    ]:
        assert (
            only(removals, mutation="ES-M06", method=CLOSED, view=FULL, intent=intent)[
                "mutant_verdict"
            ]
            == expected
        )


def test_loss_sensitivity_and_plots() -> None:
    assert loss(dict(incorrect_satisfactions=2, false_positive=3, unknown=5), 10, 3, 5) == 54
    for r in read(OUT / "decision-utility.csv"):
        assert int(r["loss"]) == sum(
            int(r[k]) * int(r[v])
            for k, v in [("c_fs", "false_sat"), ("c_fv", "false_viol"), ("c_u", "unknown")]
        )
    for f in ("risk-coverage.svg", "decision-utility.svg"):
        assert ElementTree.parse(OUT / f).getroot().tag.endswith("svg")


def test_blinded_review_and_missing_agreement(tmp_path: Path) -> None:
    folder = tmp_path / "blind"
    packet(folder)
    rows = read(folder / TEMPLATE)
    assert len(rows) == 33 and all(not r["reviewer_decision"] for r in rows)
    assert not (folder / "results").exists() and not (folder / "evidence").exists()
    ids = {r["mutation"] for r in rows}
    assert submissions(folder / TEMPLATE, ids) == {}
    empty = agreement({}, {}, ids)
    assert empty["kappa"] is None and empty["percent_agreement"] is None
    a = {"a": "accept", "b": "reject"}
    assert agreement(a, a, set(a))["kappa"] == 1
    assert agreement(a, {"a": "accept"}, set(a))["kappa"] is None
    assert agreement(a, {"a": "reject", "b": "accept"}, set(a))["kappa"] == -1


def test_manifest_and_review_integrity() -> None:
    release = json.loads((OUT / "manifest.json").read_bytes())
    assert inspect_inputs() == json.loads((OUT / "input-hashes.json").read_bytes())
    for name, digest in release["artifacts_sha256"].items():
        assert sha(OUT / name) == digest
    with pytest.raises(ValueError, match="Changed input"):
        check_files({"cases/subjects.lock.yaml": "wrong"})
