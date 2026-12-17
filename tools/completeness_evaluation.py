"""Role-local inference. Scoring and reviewed labels enter only after decisions."""

import csv
from collections.abc import Iterator
from itertools import chain
from pathlib import Path

from completeness_pins import PRIOR, ROOT
from completeness_scopes import Authority, authority

from archdrift.analysis.coverage import CompleteSlice
from archdrift.analysis.ecac import (
    Assessment,
    Intent,
    Policy,
    Verdict,
    _obligations,
    assess_contract,
    assess_document,
    naive_union,
)
from archdrift.analysis.fusion import ReconstructionResult, reconstruct_observed_graph
from archdrift.analysis.normalize import (
    CanonicalCandidate,
    CanonicalNodeCandidate,
    CanonicalRelationCandidate,
)
from archdrift.experiments.ablation import LABEL, Role
from archdrift.experiments.evaluation import (
    EXPANDED,
    FULL,
    ROLES,
    Pair,
    Row,
    edges,
    encode,
    inputs,
    signature,
)
from archdrift.experiments.evaluation_replay import document, table
from archdrift.model.contract import (
    ArchitectureContract,
    ArchitectureContractDocument,
    ForbiddenRelationContract,
    RequiredRelationContract,
)
from archdrift.model.evidence import EvidenceRecord, EvidenceType
from archdrift.model.graph import (
    ArchitectureNode,
    ArchitectureRelation,
    NodeType,
    ReconstructionMode,
    RelationType,
)

NAIVE = "Naive Union"
WITNESS = "Witness-Only Union"
ECAC = "ECAC"
CLOSED = "ECAC with certificates"
PARTIAL = "ECAC with mutant outage"
METHODS = (NAIVE, WITNESS, ECAC, CLOSED)
type Proofs = tuple[CompleteSlice, ...]
type Records = dict[str, EvidenceRecord]


def read(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def witness_only_union(
    view: ReconstructionResult, document: ArchitectureContractDocument, *, policy: Policy
) -> tuple[Assessment, ...]:
    """Abstain on unsupported legacy decisions without testing completeness."""
    return tuple(
        d
        if d.verdict == Verdict.UNKNOWN or (d.reason == "LEGACY_PRESENCE" and d.support)
        else d.model_copy(
            update={"verdict": Verdict.UNKNOWN, "reason": "NO_POSITIVE_WITNESS", "support": ()}
        )
        for d in naive_union(view, document, policy=policy)
    )


def candidates(
    pairs: list[Pair], out: Path
) -> dict[str, tuple[Authority, ReconstructionResult, Proofs]]:
    # Deduplicate by actual role snapshot, never by a desired contract or verdict.
    checked = {}
    rejected = []
    issued = []
    certificates = []
    seen = set()
    for p in pairs:
        for role in ROLES:
            snapshot = p.files(role)[0]
            if snapshot in seen:
                continue
            seen.add(snapshot)
            variant = "baseline" if role == "baseline" else p.mid
            info = dict(
                system=p.case.system_id,
                revision=p.pin,
                role=role,
                variant=variant,
                snapshot=snapshot,
            )
            if p.historical:
                rejected.append(
                    dict(
                        info,
                        selector="descriptor bundle",
                        reason="Historical input lacks a verified descriptor identity",
                    )
                )
                continue
            try:
                source = authority(p.case.system_id, variant, p.pin, snapshot)
                view = source.project()
                slices = source.issue(view)
            except (ValueError, FileNotFoundError) as exc:
                rejected.append(dict(info, selector="descriptor bundle", reason=str(exc)))
                continue
            checked[snapshot] = (source, view, slices)
            rejected.append(
                dict(
                    info,
                    selector="published port or ingress",
                    reason="Published socket, external flag or proxy route lacks an exhaustive "
                    "mapping to canonical EXPOSES_TO destinations",
                )
            )
            for c in slices:
                actual = {e for e in view.graph.relation_identities if c.covers(*e)}
                expected = set(c.inventory)
                state = "verified" if actual == expected else "conflict"
                attributes = dict(
                    info,
                    scope=c.scope_id,
                    artifact=source.artifact,
                    sha256=source.digest,
                    acquisition=source.acquisition,
                    family=Intent.DECLARED,
                    source=c.source,
                    relation=c.relation,
                    target="all in named projection",
                    locator=c.proof.locator,
                    proof=c.proof.fingerprint(),
                    validation=state,
                )
                issued.append(
                    dict(
                        attributes,
                        enumerated=edges(expected),
                        observed=edges(actual),
                        missing=edges(expected - actual),
                        unexpected=edges(actual - expected),
                    )
                )
                certificates.append(
                    dict(
                        attributes,
                        dependencies=source.companions,
                        domain=source.domain,
                        certificate=c.model_dump(mode="json"),
                    )
                )
    table(out / "certificate-rejections.csv", rejected)
    table(out / "certificate-validation.csv", issued)
    with (out / "completeness-certificates.jsonl").open(
        "x", encoding="utf-8", newline="\n"
    ) as stream:
        for item in certificates:
            stream.write(encode(item) + "\n")
    return checked


def coverage(contract: ArchitectureContract, proofs: Proofs) -> bool:
    required, forbidden = _obligations(contract)
    return all(
        any(
            s.covers(q.source, q.relation, q.target) and q.target in s.proof.attributes["boundary"]
            for s in proofs
        )
        for q in chain(chain.from_iterable(required), forbidden)
    )


def evaluate(
    pair: Pair,
    role: Role,
    view: ReconstructionResult,
    label: str,
    policy: Policy,
    records: Records,
    proofs: Proofs = (),
) -> Iterator[Row]:
    doc = pair.truth.contracts
    if proofs:
        if policy.intent != Intent.DECLARED or any(
            s.scope_id != policy.scope_id
            or s.graph != view.graph.metadata
            or s.graph.variant != s.scope_id
            for s in proofs
        ):
            raise ValueError("A bounded proof cannot close a broader scope")
        selected = tuple(c for c in doc.contracts if coverage(c, proofs))
        if not selected:
            return
        doc = doc.model_copy(update={"contracts": selected})
    variants = {
        NAIVE: naive_union(view, doc, policy=policy),
        WITNESS: witness_only_union(view, doc, policy=policy),
        ECAC: assess_document(view, doc, policy=policy),
        CLOSED: assess_document(view, doc, policy=policy, completeness=proofs),
    }
    if proofs:
        variants[PARTIAL] = assess_document(
            view, doc, policy=policy, completeness=proofs if role == "baseline" else ()
        )
    for support in view.relation_support:
        for e in support.evidence:
            records[e.fingerprint()] = e
    neg = {s.proof.fingerprint(): s.proof for s in proofs}
    records.update(neg)
    for method, results in variants.items():
        for d in results:
            contract = doc.get_contract(d.contract_id)
            certified = d.verdict != Verdict.UNKNOWN and bool(neg.keys() & set(d.support))
            yield dict(
                system=pair.case.system_id,
                mutation=pair.mid,
                role=role,
                view=label,
                intent=policy.intent,
                scope=policy.scope_id,
                contract=d.contract_id,
                type=contract.type,
                method=method,
                verdict=d.verdict,
                reason=d.reason,
                eligible=bool(proofs) and coverage(contract, proofs),
                certified_absence=certified,
                proof_refs="|".join(sorted(neg.keys() & set(d.support))),
                positive_refs="|".join(sorted(set(d.support) - neg.keys())),
                located=bool(d.support)
                and all(k in records and records[k].locator for k in d.support),
                gap_families="|".join(sorted({g.family for g in d.gaps})),
                missing_nodes="|".join(d.missing_nodes),
                gaps=encode([g.model_dump(mode="json") for g in d.gaps]),
                _decision=d,
            )


def replay(out: Path, pairs: list[Pair]) -> tuple[list[Row], Records]:
    bounded = candidates(pairs, out)
    old = {
        (r["mutation"], r["view"], r["method"], r["contract"]): r
        for r in read(ROOT / PRIOR / "contract-decisions.csv")
        if r["profile"] == EXPANDED
    }
    full = {(r["mutation"], r["method"]): r for r in read(ROOT / PRIOR / "per-mutation.csv")}
    ledger = []
    records: Records = {}
    remaining = {(key, role) for key in old for role in ROLES}
    for p in pairs:
        for role in ROLES:
            data = inputs(ROOT, p, role)
            for selection in data.views(p, role):
                graph = selection.reconstruction
                if graph is None:
                    raise ValueError("Missing expanded input")
                label = "+".join(LABEL[x] for x in selection.families)
                scope = f"{p.mid}/{EXPANDED}/{label}/1/100/None/{role}"
                group = list(
                    evaluate(
                        p,
                        role,
                        graph,
                        label,
                        Policy(scope_id=scope, intent=Intent.STRUCTURAL),
                        records,
                    )
                )
                for r in group:
                    if r["method"] not in (NAIVE, ECAC):
                        continue
                    key = (p.mid, label, r["method"], r["contract"])
                    remaining.remove((key, role))
                    expected = old[key]
                    if (r["verdict"], r["reason"], r["positive_refs"]) != (
                        expected[role],
                        expected[role + "_reason"],
                        expected[role + "_support"],
                    ):
                        raise ValueError(f"Changed paired evaluation decision {key}")
                ledger.extend(group)
                if label == FULL:
                    for method in (NAIVE, ECAC):
                        verdicts = tuple(r["_decision"] for r in group if r["method"] == method)
                        if signature(graph, verdicts) != full[p.mid, method][role + "_signature"]:
                            raise ValueError(f"Changed role support for {p.mid}")
                    for intent in (Intent.DECLARED, Intent.POTENTIAL, Intent.OBSERVED):
                        ledger.extend(
                            evaluate(
                                p,
                                role,
                                graph,
                                label,
                                Policy(scope_id=scope, intent=intent),
                                records,
                            )
                        )
            item = bounded.get(p.files(role)[0])
            if item:
                source, projected, certs = item
                ledger.extend(
                    evaluate(p, role, projected, "Bounded", source.policy(), records, certs)
                )
    if remaining:
        raise ValueError("Unmatched paired evaluation decisions")
    exported = [{k: v for k, v in r.items() if not k.startswith("_")} for r in ledger]
    table(out / "intent-aware-decisions.csv", exported)
    needed = {k for r in ledger for k in r["_decision"].support}
    document(
        out / "support.json",
        {k: records[k].model_dump(mode="json", exclude_none=True) for k in needed},
    )
    return ledger, records


def controls() -> list[Row]:
    """Exercise the stock evaluator on an isolated two-service universe."""
    typ = RelationType.CALLS
    edge = ArchitectureRelation(source="a", target="b", relation=typ)
    a, b = [ArchitectureNode(id=x, type=NodeType.SERVICE) for x in ("a", "b")]
    witness = EvidenceRecord(
        type=EvidenceType.DEPLOYMENT_CONFIG, artifact="fixture", locator="slot"
    )
    proof = witness.model_copy(update={"locator": "manifest"})
    data: list[CanonicalCandidate] = [
        CanonicalNodeCandidate(node=n, evidence=(witness,)) for n in (a, b)
    ]
    rows = []
    for present in (False, True):
        if present:
            data.append(
                CanonicalRelationCandidate(
                    source_node=a, target_node=b, relation=edge, evidence=(witness,)
                )
            )
        graph = reconstruct_observed_graph(
            system_id="synthetic",
            variant="test",
            revision="fixture",
            candidates=tuple(data),
            mode=ReconstructionMode.NON_RUNTIME,
        )
        truth = (edge.identity,) if present else ()
        cert = CompleteSlice(
            graph=graph.graph.metadata,
            scope_id="fixture",
            source="a",
            target="b",
            relation=typ,
            inventory=truth,
            proof=proof,
            justification="Exhaustive synthetic slot",
        )
        for kind in (RequiredRelationContract, ForbiddenRelationContract):
            contract = kind(id="synthetic", source="a", target="b", relation=typ)
            for name, slices in [
                ("unavailable", ()),
                ("complete", (cert,)),
                ("mismatched", (cert.model_copy(update={"scope_id": "unrelated"}),)),
                (
                    "contradictory",
                    (cert.model_copy(update={"inventory": () if present else (edge.identity,)}),),
                ),
            ]:
                decision = assess_contract(
                    graph,
                    contract,
                    policy=Policy(scope_id="fixture", intent=Intent.DECLARED),
                    completeness=slices,
                )
                rows.append(
                    dict(
                        population="synthetic",
                        fixture=name,
                        present=present,
                        contract_type=contract.type,
                        verdict=decision.verdict,
                        reason=decision.reason,
                        conflict=any(g.reason == "CONFLICT" for g in decision.gaps),
                    )
                )
    return rows
