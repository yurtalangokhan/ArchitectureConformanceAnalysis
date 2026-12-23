from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from archdrift.analysis.conformance import ConformanceEvaluationError, evaluate_contract_document
from archdrift.analysis.coverage import CompleteSlice
from archdrift.analysis.ecac import (
    Assessment,
    Intent,
    Policy,
    Verdict,
    assess_contract,
    assess_document,
    naive_union,
)
from archdrift.analysis.fusion import ReconstructionResult, reconstruct_observed_graph
from archdrift.analysis.metrics import MetricsConsistencyError, decision_metrics
from archdrift.analysis.normalize import (
    CanonicalCandidate,
    CanonicalNodeCandidate,
    CanonicalRelationCandidate,
)
from archdrift.experiments.ecac import run_comparison
from archdrift.model.contract import (
    ArchitectureContract,
    ArchitectureContractDocument,
    CommunicationModeContract,
    ExposureContract,
    ForbiddenRelationContract,
    MediationContract,
    RequiredRelationContract,
    ResourceOwnershipContract,
)
from archdrift.model.evidence import EvidenceRecord, EvidenceType
from archdrift.model.graph import (
    ArchitectureNode,
    ArchitectureRelation,
    NodeType,
    ReconstructionMode,
    RelationIdentity,
    RelationType,
)

ROOT = Path(__file__).resolve().parents[1]
CALL = RelationType.CALLS
EXPOSE = RelationType.EXPOSES_TO
READ, WRITE = RelationType.READS_FROM, RelationType.WRITES_TO
CONFIG, SOURCE, TRACE = (
    EvidenceType.DEPLOYMENT_CONFIG,
    EvidenceType.SOURCE_CODE,
    EvidenceType.RUNTIME_TRACE,
)
EDGE = ("a", CALL, "b")
FORBID = ForbiddenRelationContract(id="F", source="a", relation=CALL, target="b")
REQUIRE = RequiredRelationContract(id="R", source="a", relation=CALL, target="b")
DECLARED = Policy(intent=Intent.DECLARED, scope_id="fixture-v1")
OBSERVED = Policy(intent=Intent.OBSERVED, scope_id="fixture-v1")
STRUCTURAL = Policy(intent=Intent.STRUCTURAL, scope_id="fixture-v1")


def node(name: str) -> ArchitectureNode:
    return ArchitectureNode(id=name, type=NodeType.SERVICE)


def view(
    *edges: RelationIdentity,
    types: tuple[EvidenceType, ...] = (CONFIG,),
    nodes: tuple[str, ...] = (),
) -> ReconstructionResult:
    candidates: list[CanonicalCandidate] = []
    for kind in types:
        record = EvidenceRecord(
            type=kind,
            artifact=kind.value,
            locator="fixture",
            attributes={"sampled": 1.0, "success": True},
        )
        for name in nodes:
            candidates.append(CanonicalNodeCandidate(node=node(name), evidence=(record,)))
        for source, relation, target in edges:
            candidates.append(
                CanonicalRelationCandidate(
                    source_node=node(source),
                    target_node=node(target),
                    relation=ArchitectureRelation(source=source, relation=relation, target=target),
                    evidence=(record,),
                )
            )
    return reconstruct_observed_graph(
        system_id="fixture",
        variant="v1",
        revision="pinned",
        candidates=tuple(candidates),
        mode=ReconstructionMode.FUSED,
    )


def closed(
    source: str | None = "a",
    relation: RelationType = CALL,
    target: str | None = "b",
    kind: EvidenceType = CONFIG,
    members: tuple[RelationIdentity, ...] = (),
) -> CompleteSlice:
    return CompleteSlice(
        graph=view().graph.metadata,
        scope_id="fixture-v1",
        source=source,
        relation=relation,
        target=target,
        inventory=members,
        justification="Independent exhaustive enumeration of the finite fixture",
        proof=EvidenceRecord(
            type=kind, artifact="inventory", locator=f"{source}/{relation}/{target}"
        ),
    )


def assess(
    graph: ReconstructionResult,
    contract: ArchitectureContract,
    *certs: CompleteSlice,
    policy: Policy = DECLARED,
) -> Assessment:
    return assess_contract(graph, contract, policy=policy, completeness=certs)


@pytest.mark.parametrize(
    ("contract", "present", "absent"),
    [
        (FORBID, Verdict.VIOLATED, Verdict.SATISFIED),
        (REQUIRE, Verdict.SATISFIED, Verdict.VIOLATED),
    ],
)
def test_relation_needs_witness_or_matching_closure(
    contract: ArchitectureContract, present: Verdict, absent: Verdict
) -> None:
    assert assess(view(EDGE), contract).verdict == present
    endpoints = view(nodes=("a", "b"))
    assert assess(endpoints, contract).verdict == Verdict.UNKNOWN
    assert (
        assess(view(nodes=("a", "b"), types=(TRACE,)), contract, policy=OBSERVED).verdict
        == Verdict.UNKNOWN
    )
    cert = closed()
    result = assess(endpoints, contract, cert)
    assert result.verdict == absent
    assert result.support == (cert.proof.fingerprint(),)
    for other in (
        closed("x"),
        closed(target="c"),
        closed(relation=READ),
        closed(kind=TRACE),
        cert.model_copy(update={"scope_id": "different-run"}),
        cert.model_copy(update={"graph": cert.graph.model_copy(update={"variant": "v2"})}),
    ):
        assert assess(endpoints, contract, other).verdict == Verdict.UNKNOWN


def test_no_runtime_inference_or_cross_family_conflict() -> None:
    graph = view(EDGE, types=(CONFIG, SOURCE))
    potential = Policy(intent=Intent.POTENTIAL, scope_id="fixture-v1")
    assert assess(graph, FORBID, policy=potential).verdict == Verdict.VIOLATED
    unknown = assess(graph, FORBID, policy=OBSERVED)
    assert unknown.verdict == Verdict.UNKNOWN and not unknown.support
    assert unknown.gaps[0].family == Intent.OBSERVED
    absence = closed(kind=TRACE)
    assert assess(graph, FORBID, absence, policy=OBSERVED).verdict == Verdict.SATISFIED
    assert assess(graph, FORBID, absence, policy=STRUCTURAL).verdict == Verdict.VIOLATED
    assert assess(view(), FORBID, absence, closed(), policy=STRUCTURAL).verdict == Verdict.UNKNOWN
    assert (
        assess(view(), FORBID, absence, closed(), closed(kind=SOURCE), policy=STRUCTURAL).verdict
        == Verdict.SATISFIED
    )


def test_same_family_conflict_is_not_resolved_by_vote_or_oracle() -> None:
    graph = view(EDGE)
    conflict = assess(graph, FORBID, closed(), closed())
    assert conflict.verdict == Verdict.UNKNOWN and conflict.reason == "CONFLICT"
    assert len(conflict.support) == 2
    # An inventory cannot create an observed positive on its own.
    assert assess(view(), REQUIRE, closed(members=(EDGE,))).reason == "CONFLICT"
    with pytest.raises(ValidationError, match="outside"):
        closed(target="c", members=(EDGE,))
    with pytest.raises(ValidationError, match="component"):
        closed(None, CALL, None)
    with pytest.raises(ValidationError, match="located"):
        CompleteSlice.model_validate(
            {**closed().model_dump(), "proof": {"artifact": "inventory", "type": CONFIG}}
        )


def test_ownership_needs_complete_inbound_scope_and_preserves_non_owner() -> None:
    contract = ResourceOwnershipContract(id="O", owner="owner", resource="db")
    access = ("owner", READ, "db")
    read = closed(None, READ, "db", members=(access,))
    write = closed(None, WRITE, "db")
    graph = view(access)
    assert assess(graph, contract, read).verdict == Verdict.UNKNOWN
    assert assess(graph, contract, read, closed("x", WRITE, "db")).verdict == Verdict.UNKNOWN
    assert assess(graph, contract, read, write).verdict == Verdict.SATISFIED
    witness = assess(view(("x", READ, "db")), contract)
    assert witness.verdict == Verdict.VIOLATED and witness.gaps
    # One disputed identity cannot veto a separate decisive access.
    graph = view(("x", READ, "db"), ("y", READ, "db"))
    assert assess(graph, contract, closed("x", READ, "db")).verdict == Verdict.VIOLATED


def test_exposure_includes_unseen_disallowed_targets_and_required_alternatives() -> None:
    contract = ExposureContract(
        id="X", subject="a", allowed_targets=("b", "c"), require_exposure=True
    )
    allowed = ("a", EXPOSE, "b")
    assert assess(view(allowed), contract).verdict == Verdict.UNKNOWN
    assert (
        assess(view(allowed), contract, closed("a", EXPOSE, None, members=(allowed,))).verdict
        == Verdict.SATISFIED
    )
    assert assess(view(("a", EXPOSE, "outside")), contract).verdict == Verdict.VIOLATED
    b, c = closed("a", EXPOSE, "b"), closed("a", EXPOSE, "c")
    assert assess(view(), contract, b).verdict == Verdict.UNKNOWN
    assert assess(view(), contract, b, c).reason == "REQUIRED_ABSENT"
    optional = contract.model_copy(update={"require_exposure": False})
    assert assess(view(), optional, b, c).verdict == Verdict.UNKNOWN
    assert assess(view(), optional, closed("a", EXPOSE, None)).verdict == Verdict.SATISFIED


def test_mediation_bypass_and_missing_legs() -> None:
    contract = MediationContract(
        id="M",
        source="a",
        mediator="m",
        target="b",
        source_to_mediator_relation=CALL,
        mediator_to_target_relation=CALL,
        direct_relation=CALL,
    )
    first, last = ("a", CALL, "m"), ("m", CALL, "b")
    assert assess(view(first), contract).verdict == Verdict.UNKNOWN
    assert assess(view(first), contract, closed("m")).verdict == Verdict.VIOLATED
    bypass = assess(view(EDGE), contract)
    assert bypass.reason == "FORBIDDEN_PRESENT" and len(bypass.gaps) == 2
    assert assess(view(first, last), contract).verdict == Verdict.UNKNOWN
    assert assess(view(first, last), contract, closed()).verdict == Verdict.SATISFIED
    permissive = contract.model_copy(update={"forbid_direct": False, "direct_relation": None})
    assert assess(view(first, last), permissive).verdict == Verdict.SATISFIED


def test_communication_mode_requires_closure_for_every_disallowed_type() -> None:
    contract = CommunicationModeContract(id="C", source="a", target="b", allowed_relations=(CALL,))
    forbidden = [closed(relation=r) for r in RelationType if r != CALL]
    assert assess(view(EDGE), contract, *forbidden[:-1]).verdict == Verdict.UNKNOWN
    assert assess(view(EDGE), contract, *forbidden).verdict == Verdict.SATISFIED
    assert assess(view(EDGE, ("a", WRITE, "b")), contract).verdict == Verdict.VIOLATED


def test_comparator_matches_legacy_and_shares_intent() -> None:
    document = ArchitectureContractDocument(system_id="fixture", contracts=(REQUIRE, FORBID))
    graph = view(nodes=("a", "b"))
    legacy = evaluate_contract_document(graph.graph, document)
    naive = naive_union(graph, document, policy=STRUCTURAL)
    assert [d.verdict.value for d in naive] == [d.status.value for d in legacy.evaluations]
    assert all(
        d.verdict == Verdict.UNKNOWN for d in assess_document(graph, document, policy=STRUCTURAL)
    )
    narrow = naive_union(view(EDGE), document, policy=OBSERVED)
    assert all(d.verdict == Verdict.UNKNOWN and d.missing_nodes for d in narrow)
    with pytest.raises(ConformanceEvaluationError):
        assess_document(graph, document.model_copy(update={"system_id": "other"}), policy=OBSERVED)


def test_order_and_duplicates_do_not_change_serialized_decisions() -> None:
    a = view(EDGE, types=(CONFIG, SOURCE, TRACE))
    b = view(EDGE, EDGE, types=(TRACE, SOURCE, CONFIG))
    certs = (closed(), closed(kind=SOURCE), closed(kind=TRACE))
    left = assess(a, FORBID, *certs, policy=STRUCTURAL)
    right = assess(b, FORBID, *reversed(certs), policy=STRUCTURAL)
    assert left.model_dump_json() == right.model_dump_json()
    assert left.verdict == Verdict.UNKNOWN and len(left.support) == 6


def test_metrics_include_abstentions_and_unlocated_provenance() -> None:
    decision = assess(view(EDGE), FORBID)
    absence = assess(view(), FORBID, closed())
    unknown = assess(view(), FORBID)
    rows = [
        (True, decision),
        (True, absence),
        (True, unknown),
        (False, decision),
        (False, absence),
        (False, unknown),
    ]
    ref = closed().proof
    m = decision_metrics(rows, {ref.fingerprint(): ref})
    assert m["precision"] == 1 / 2 and m["recall"] == 1 / 3
    assert m["f1"] == pytest.approx(0.4)
    assert m["decision_coverage"] == 4 / 6 and m["unknown_rate"] == 2 / 6
    assert m["incorrect_satisfaction_rate"] == m["incorrect_violation_rate"] == 1 / 3
    assert m["conditional_accuracy"] == 2 / 4 and m["overall_effectiveness"] == 2 / 6
    assert m["provenance_completeness"] == 2 / 4
    unlocated = ref.model_copy(update={"locator": None})
    unsupported = absence.model_copy(update={"support": (unlocated.fingerprint(),)})
    assert (
        decision_metrics([(False, unsupported)], {unlocated.fingerprint(): unlocated})[
            "provenance_completeness"
        ]
        == 0
    )
    assert decision_metrics([(True, unknown)], {})["conditional_accuracy"] is None
    assert decision_metrics([], {})["overall_effectiveness"] is None
    with pytest.raises(MetricsConsistencyError):
        decision_metrics([(True, unknown), (True, assess(view(), FORBID, policy=OBSERVED))], {})


@pytest.mark.integration
def test_comparison_replays_roles_and_leaves_incompatible_claims_unscored(tmp_path: Path) -> None:
    run_comparison(ROOT, tmp_path)
    published = ROOT / "results/study/contracts-v1"
    for name in ("comparison.md", "comparison.csv"):
        assert (tmp_path / name).read_bytes() == (published / name).read_bytes()
    data = json.loads((tmp_path / "assessments.json").read_bytes())
    published_data = json.loads((published / "assessments.json").read_bytes())
    # The project-wide fingerprint also changes for unrelated source edits.
    assert data == {
        **published_data,
        "implementation_fingerprint": data["implementation_fingerprint"],
    }
    assert len(data["cases"]) == 16
    assert not data["complete_slices"]
    fused = {}
    for row in data["assessments"]:
        naive, ecac = (row["decisions"][method] for method in ("Naive Union", "ECAC"))
        assert naive["policy"] == ecac["policy"] and naive["contract_id"] == ecac["contract_id"]
        if row["mode"] == "FUSED":
            key = row["mutation"], row["role"], ecac["contract_id"], ecac["policy"]["intent"]
            assert key not in fused
            fused[key] = ecac["verdict"]
        if ecac["policy"]["intent"] != "STRUCTURAL" or row["role"] == "baseline":
            assert row["expected_violation"] is None
        if ecac["verdict"] == "UNKNOWN":
            assert ecac["gaps"]
        for ref in ecac["support"]:
            record = data["evidence"][ref]
            if record["type"] == "RUNTIME_TRACE":
                assert record["artifact"].endswith(row["role"] + ".otlp.json")
    for case in ("AS-M02", "AS-M03"):
        for role in ("baseline", "mutant"):
            assert fused[case, role, "AS-C001", "STRUCTURAL"] == "VIOLATED"
    assert fused["ES-M02", "mutant", "ES-C002", "DECLARED"] == "VIOLATED"
    assert fused["ES-M02", "mutant", "ES-C002", "OBSERVED"] == "UNKNOWN"
    for summary in data["summary"]:
        n = summary["total"]
        assert n == sum(
            row["mode"] == summary["mode"] and row["expected_violation"] is not None
            for row in data["assessments"]
        )
        assert (
            n == summary["definitive"] + summary["unknown_positive"] + summary["unknown_negative"]
        )
