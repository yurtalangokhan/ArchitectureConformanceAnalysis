"""Observed changes and attribution for the historical positive-edge contracts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from archdrift.analysis.conformance import ConformanceReport, evaluate_contract_document
from archdrift.analysis.fusion import ReconstructionResult
from archdrift.analysis.graph_delta import compute_graph_delta
from archdrift.analysis.metrics import (
    SetDetectionMetrics,
    compute_set_detection_metrics,
    evaluate_structural_detection,
)
from archdrift.model.contract import ArchitectureContractDocument
from archdrift.model.evidence import EvidenceType
from archdrift.model.graph import ReconstructionMode, RelationIdentity
from archdrift.model.mutation import MutationOracle

CONFIG = {EvidenceType.DEPLOYMENT_CONFIG, EvidenceType.REPOSITORY_CONFIG}


class Attribution(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    comparable: bool
    pre_existing: tuple[str, ...]
    persisting: tuple[str, ...]
    newly_observed: tuple[str, ...]
    confirmed_new_declarations: tuple[str, ...]
    uncertain_introduction: tuple[str, ...]
    resolved_declarations: tuple[str, ...]
    uncertain_resolution: tuple[str, ...]
    added_nodes: tuple[str, ...]
    added_relations: tuple[RelationIdentity, ...]
    confirmed_relation_declarations: tuple[RelationIdentity, ...]
    nodes_no_longer_observed: tuple[str, ...]
    relations_no_longer_observed: tuple[RelationIdentity, ...]


def _declarations(
    present: ReconstructionResult, other: ReconstructionResult
) -> set[RelationIdentity]:
    """Only compare declarations where the same descriptor covers both endpoints."""

    def providers(node_id: str) -> set[EvidenceType]:
        support = other.get_node_support(node_id)
        return {e.type for e in support.evidence} & CONFIG if support else set()

    return {
        support.relation.identity
        for support in present.relation_support
        if support.relation.identity not in other.graph.relation_identities
        and providers(support.relation.source)
        & providers(support.relation.target)
        & {e.type for e in support.evidence}
    }


def _violations_supported_by(
    report: ConformanceReport, relations: set[RelationIdentity]
) -> set[str]:
    return {
        evaluation.contract_id
        for evaluation in report.evaluations
        if evaluation.violating_relations
        and all(r.identity in relations for r in evaluation.violating_relations)
    }


def attribute_changes(
    baseline: ReconstructionResult,
    mutant: ReconstructionResult,
    contracts: ArchitectureContractDocument,
    *,
    matched_descriptors: bool = False,
) -> Attribution:
    """This step has no access to the mutation oracle or reference architecture."""
    mode = baseline.graph.metadata.reconstruction_mode
    if mode != mutant.graph.metadata.reconstruction_mode:
        raise ValueError("Cannot pair different reconstruction modes")
    before = evaluate_contract_document(baseline.graph, contracts)
    after = evaluate_contract_document(mutant.graph, contracts)
    old, current = before.violated_contract_ids, after.violated_contract_ids

    # A missing modality is not an empty architecture. Preserve partial conformance,
    # but do not score an asymmetric comparison as a change.
    def channels(view: ReconstructionResult) -> set[EvidenceType]:
        return {e.type for node in view.node_support for e in node.evidence}

    def available(view: ReconstructionResult) -> bool:
        types = channels(view)
        if mode is ReconstructionMode.FUSED:
            return EvidenceType.RUNTIME_TRACE in types and bool(
                types - {EvidenceType.RUNTIME_TRACE}
            )
        return bool(types)

    comparable = available(baseline) and available(mutant)
    delta = compute_graph_delta(baseline.graph, mutant.graph) if comparable else None
    new = current - old if comparable else frozenset()
    confirmed: set[RelationIdentity] = set()
    resolved: set[str] = set()
    if comparable and matched_descriptors and mode is not ReconstructionMode.RUNTIME:
        confirmed = _declarations(mutant, baseline)
        if mode is ReconstructionMode.NON_RUNTIME:
            resolved = _violations_supported_by(before, _declarations(baseline, mutant))
            resolved.intersection_update(after.satisfied_contract_ids)
    introduced = new & _violations_supported_by(after, confirmed)
    return Attribution(
        comparable=comparable,
        pre_existing=tuple(sorted(old)),
        persisting=tuple(sorted(old & current)),
        newly_observed=tuple(sorted(new)),
        confirmed_new_declarations=tuple(sorted(introduced)),
        uncertain_introduction=tuple(sorted(current - old - introduced)),
        resolved_declarations=tuple(sorted(resolved)),
        uncertain_resolution=tuple(sorted(old - current - resolved)),
        added_nodes=tuple(sorted(delta.added_node_ids)) if delta else (),
        added_relations=tuple(sorted(delta.added_relation_identities)) if delta else (),
        confirmed_relation_declarations=tuple(sorted(confirmed)),
        nodes_no_longer_observed=tuple(sorted(delta.removed_node_ids)) if delta else (),
        relations_no_longer_observed=tuple(sorted(delta.removed_relation_identities))
        if delta
        else (),
    )


class PairedMetrics(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    contracts: SetDetectionMetrics
    structural: SetDetectionMetrics
    relations: SetDetectionMetrics
    confirmed_contracts: SetDetectionMetrics
    confirmed_relations: SetDetectionMetrics
    unexpected_relations: tuple[RelationIdentity, ...]
    detected: bool
    confirmed: bool


def score_changes(
    baseline: ReconstructionResult,
    mutant: ReconstructionResult,
    changes: Attribution,
    oracle: MutationOracle,
) -> PairedMetrics | None:
    """Score predictions only after inference. All historical oracles add relations."""
    expected = oracle.expected_delta
    if expected.added_nodes or expected.removed_nodes or expected.removed_relations:
        raise ValueError("historical requires relation-addition oracles")
    if not changes.comparable:
        return None
    ids = set(oracle.expected_violated_contracts)
    structural = evaluate_structural_detection(
        baseline=baseline.graph, observed=mutant.graph, expected=expected
    )
    contracts = compute_set_detection_metrics(expected=ids, predicted=set(changes.newly_observed))
    confirmed_contracts = compute_set_detection_metrics(
        expected=ids, predicted=set(changes.confirmed_new_declarations)
    )
    confirmed_relations = compute_set_detection_metrics(
        expected=expected.added_relation_identities,
        predicted=set(changes.confirmed_relation_declarations),
    )
    return PairedMetrics(
        contracts=contracts,
        structural=structural.overall,
        relations=structural.added_relations,
        confirmed_contracts=confirmed_contracts,
        confirmed_relations=confirmed_relations,
        unexpected_relations=tuple(
            sorted(set(changes.added_relations) - expected.added_relation_identities)
        ),
        detected=bool(ids) and contracts.false_negative == structural.overall.false_negative == 0,
        confirmed=bool(ids)
        and confirmed_contracts.false_negative == confirmed_relations.false_negative == 0,
    )
