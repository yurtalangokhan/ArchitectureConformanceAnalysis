"""Three-valued conformance over the existing union graph and its support records."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from archdrift.analysis.conformance import (
    ConformanceEvaluationError,
    ConformanceStatus,
    evaluate_contract_document,
)
from archdrift.analysis.coverage import CompleteSlice
from archdrift.analysis.fusion import ReconstructionResult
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
from archdrift.model.graph import ArchitectureGraph, GraphRole, RelationIdentity, RelationType


class Intent(StrEnum):
    DECLARED = "DECLARED"
    POTENTIAL = "POTENTIAL"
    OBSERVED = "OBSERVED"
    STRUCTURAL = "STRUCTURAL"


FAMILY = {
    EvidenceType.DEPLOYMENT_CONFIG: Intent.DECLARED,
    EvidenceType.REPOSITORY_CONFIG: Intent.DECLARED,
    EvidenceType.API_SPEC: Intent.DECLARED,
    EvidenceType.SOURCE_CODE: Intent.POTENTIAL,
    EvidenceType.RUNTIME_TRACE: Intent.OBSERVED,
}


class Policy(BaseModel):
    """The caller names the exact input boundary, including the execution if applicable."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    intent: Intent
    scope_id: str = Field(min_length=1)

    @property
    def families(self) -> tuple[Intent, ...]:
        if self.intent == Intent.STRUCTURAL:
            return (Intent.DECLARED, Intent.POTENTIAL, Intent.OBSERVED)
        return (self.intent,)


class Verdict(StrEnum):
    SATISFIED = "SATISFIED"
    VIOLATED = "VIOLATED"
    UNKNOWN = "UNKNOWN"


class Gap(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    family: Intent
    source: str | None
    relation: RelationType
    target: str | None
    excluded: tuple[str, ...]
    reason: Literal["INCOMPLETE_SCOPE", "CONFLICT"]


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    contract_id: str
    policy: Policy
    verdict: Verdict
    reason: str
    support: tuple[str, ...]
    gaps: tuple[Gap, ...]
    missing_nodes: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Query:
    source: str | None
    relation: RelationType
    target: str | None
    excluded: tuple[str, ...] = ()

    def accepts(self, edge: RelationIdentity) -> bool:
        source, relation, target = edge
        return (
            relation == self.relation
            and (source == self.source if self.source is not None else source not in self.excluded)
            and (target == self.target if self.target is not None else target not in self.excluded)
        )


@dataclass(frozen=True)
class _Presence:
    present: bool | None
    support: tuple[str, ...]
    gaps: tuple[Gap, ...] = ()


def _refs(records: list[EvidenceRecord]) -> tuple[str, ...]:
    return tuple(sorted({e.fingerprint() for e in records}))


def _presence(
    query: _Query, view: ReconstructionResult, policy: Policy, slices: tuple[CompleteSlice, ...]
) -> _Presence:
    """Existential query. A contradiction affects only its own family and identity."""
    witnesses: list[EvidenceRecord] = []
    proofs: list[EvidenceRecord] = []
    gaps: list[Gap] = []
    for family in policy.families:
        observed = {
            s.relation.identity: records
            for s in view.relation_support
            if query.accepts(s.relation.identity)
            and (records := [e for e in s.evidence if FAMILY[e.type] == family])
        }
        closed = False
        disputed: set[RelationIdentity] = set()
        for item in slices:
            if FAMILY[item.proof.type] != family or item.relation != query.relation:
                continue
            # A narrower inventory can contradict a witness but cannot close a wider query.
            actual = {edge for edge in observed if item.covers(*edge)}
            certified = {edge for edge in item.inventory if query.accepts(edge)}
            full = item.covers(query.source, query.relation, query.target)
            if full or actual != certified:
                proofs.append(item.proof)
            closed |= full
            disputed.update(actual ^ certified)
        for edge, records in observed.items():
            (proofs if edge in disputed else witnesses).extend(records)
        if disputed or not closed:
            gaps.append(
                Gap(
                    family=family,
                    source=query.source,
                    relation=query.relation,
                    target=query.target,
                    excluded=query.excluded,
                    reason="CONFLICT" if disputed else "INCOMPLETE_SCOPE",
                )
            )

    if witnesses:
        return _Presence(True, _refs(witnesses))
    return _Presence(None if gaps else False, _refs(proofs), tuple(gaps))


def _obligations(contract: ArchitectureContract) -> tuple[list[tuple[_Query, ...]], list[_Query]]:
    """Conjunction of required alternatives and forbidden existential predicates."""
    if isinstance(contract, ForbiddenRelationContract):
        return [], [_Query(*contract.relation_identity)]
    if isinstance(contract, RequiredRelationContract):
        return [(_Query(*contract.relation_identity),)], []
    if isinstance(contract, ResourceOwnershipContract):
        return [], [
            _Query(None, r, contract.resource, (contract.owner,)) for r in contract.relations
        ]
    if isinstance(contract, ExposureContract):
        targets = contract.allowed_targets
        allowed = tuple(_Query(contract.subject, RelationType.EXPOSES_TO, t) for t in targets)
        return ([allowed] if contract.require_exposure else []), [
            _Query(contract.subject, RelationType.EXPOSES_TO, None, targets)
        ]
    if isinstance(contract, MediationContract):
        required: list[tuple[_Query, ...]] = [
            (_Query(contract.source, contract.source_to_mediator_relation, contract.mediator),),
            (_Query(contract.mediator, contract.mediator_to_target_relation, contract.target),),
        ]
        direct = contract.direct_relation
        return required, [_Query(contract.source, direct, contract.target)] if direct else []
    if isinstance(contract, CommunicationModeContract):
        return [], [
            _Query(contract.source, r, contract.target)
            for r in RelationType
            if r not in contract.allowed_relations
        ]
    raise TypeError(f"Unsupported contract: {contract!r}")


def _any_of(alternatives: list[_Presence]) -> _Presence:
    present = [a for a in alternatives if a.present]
    refs = tuple(sorted({ref for a in present or alternatives for ref in a.support}))
    if present:
        return _Presence(True, refs)
    gaps = tuple(g for a in alternatives for g in a.gaps)
    return _Presence(None if gaps else False, refs, gaps)


def assess_contract(
    view: ReconstructionResult,
    contract: ArchitectureContract,
    *,
    policy: Policy,
    completeness: tuple[CompleteSlice, ...] = (),
) -> Assessment:
    if view.graph.metadata.role != GraphRole.OBSERVED:
        raise ConformanceEvaluationError("ECAC requires an observed reconstruction")
    slices = tuple(
        item
        for item in completeness
        if item.graph == view.graph.metadata and item.scope_id == policy.scope_id
    )
    requires, forbids = _obligations(contract)
    required = [_any_of([_presence(q, view, policy, slices) for q in group]) for group in requires]
    forbidden = [_presence(q, view, policy, slices) for q in forbids]
    checks = required + forbidden
    gaps = tuple(gap for check in checks for gap in check.gaps)
    positive = [c for c in forbidden if c.present]
    negative = [c for c in required if c.present is False]
    if positive or negative:
        verdict = Verdict.VIOLATED
        reason = "FORBIDDEN_PRESENT" if positive else "REQUIRED_ABSENT"
        decisive = positive or negative
    elif gaps:
        verdict = Verdict.UNKNOWN
        reason = "CONFLICT" if any(g.reason == "CONFLICT" for g in gaps) else "INCOMPLETE_SCOPE"
        decisive = checks
    else:
        verdict = Verdict.SATISFIED
        reason = "OBLIGATIONS_MET"
        decisive = checks
    return Assessment(
        contract_id=contract.id,
        policy=policy,
        verdict=verdict,
        reason=reason,
        support=tuple(sorted({ref for check in decisive for ref in check.support})),
        gaps=gaps,
    )


def assess_document(
    view: ReconstructionResult,
    document: ArchitectureContractDocument,
    *,
    policy: Policy,
    completeness: tuple[CompleteSlice, ...] = (),
) -> tuple[Assessment, ...]:
    if view.graph.metadata.system_id != document.system_id:
        raise ConformanceEvaluationError("Reconstruction and contracts belong to different systems")
    return tuple(
        assess_contract(view, contract, policy=policy, completeness=completeness)
        for contract in document.contracts
    )


def naive_union(
    view: ReconstructionResult, document: ArchitectureContractDocument, *, policy: Policy
) -> tuple[Assessment, ...]:
    """Run the legacy evaluator. Project only for a narrower, explicitly named intent."""
    graph = view.graph
    if policy.intent != Intent.STRUCTURAL:
        graph = ArchitectureGraph(
            metadata=graph.metadata,
            nodes=tuple(
                n.node
                for n in view.node_support
                if any(FAMILY[e.type] == policy.intent for e in n.evidence)
            ),
            relations=tuple(
                s.relation
                for s in view.relation_support
                if any(FAMILY[e.type] == policy.intent for e in s.evidence)
            ),
        )
    report = evaluate_contract_document(graph, document)
    decisions = []
    for item in report.evaluations:
        unknown = item.status == ConformanceStatus.NOT_EVALUABLE
        verdict = Verdict.UNKNOWN if unknown else Verdict(item.status.value)
        witnesses = item.violating_relations
        contract = document.get_contract(item.contract_id)
        if verdict == Verdict.SATISFIED and (
            isinstance(contract, RequiredRelationContract)
            or (isinstance(contract, MediationContract) and not contract.forbid_direct)
        ):
            witnesses = item.observed_relations
        ids = {r.identity for r in witnesses}
        support = _refs(
            [
                e
                for s in view.relation_support
                if s.relation.identity in ids
                for e in s.evidence
                if FAMILY[e.type] in policy.families
            ]
        )
        reason = "LEGACY_PRESENCE" if support else "LEGACY_ASSUMED_ABSENCE"
        decisions.append(
            Assessment(
                contract_id=item.contract_id,
                policy=policy,
                verdict=verdict,
                reason="LEGACY_MISSING_NODES" if unknown else reason,
                support=support,
                gaps=(),
                missing_nodes=item.missing_nodes,
            )
        )
    return tuple(decisions)
