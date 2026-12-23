"""Offline role selection, whole-trace masks and paired evaluation for paired evaluation."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from archdrift.analysis.ecac import (
    FAMILY,
    Assessment,
    Intent,
    Policy,
    Verdict,
    assess_document,
    naive_union,
)
from archdrift.analysis.fusion import ReconstructionResult
from archdrift.analysis.metrics import decision_metrics, evaluate_structural_detection
from archdrift.analysis.non_runtime import Ablation, reconstruct_ablations
from archdrift.analysis.normalize import CanonicalCandidate
from archdrift.analysis.paired import attribute_changes
from archdrift.experiments.ablation import LABEL, SOURCE_ROOT, Role, _expanded
from archdrift.experiments.corpus import PROFILE, SUPPLEMENT_PLAN, Review, reviews
from archdrift.experiments.ecac import METHODS
from archdrift.experiments.paired import CaseAudit
from archdrift.experiments.runner import (
    CaseDefinition,
    GroundTruth,
    collect_evidence_candidates,
    load_case_definition,
    load_ground_truth,
)
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.experiments.suite import load_suite_definition
from archdrift.model.evidence import EvidenceRecord
from archdrift.model.graph import RelationIdentity

type Row = dict[str, Any]
type Candidates = tuple[CanonicalCandidate, ...]
DESIGN = Path("cases/study/evaluation-v1")
REPORT = Path("results/study/evaluation-v1")
INPUTS = Path("results/study/ablation-v1/inputs.json")
FULL = "Source+Deployment+Runtime"
ROLES: tuple[Role, Role] = ("baseline", "mutant")
EXPANDED = PROFILE.stem


def encode(obj: object) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def fingerprint(obj: object) -> str:
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def edges(relations: Iterable[RelationIdentity]) -> str:
    return "|".join(" ".join(edge) for edge in sorted(relations))


@dataclass(frozen=True)
class Pair:
    case: CaseDefinition
    pin: str
    truth: GroundTruth
    historical: CaseAudit | None
    review: Review | None
    original_source: bool

    @property
    def mid(self) -> str:
        return self.case.variant

    @property
    def targets(self) -> set[str]:
        return set(self.truth.oracle.expected_violated_contracts)

    def files(self, role: Role) -> tuple[str, str, str]:
        case = self.case
        before = role == "baseline"
        (trace,) = case.runtime.baseline_otlp_files if before else case.runtime.otlp_files
        (snapshot,) = (case.baseline_non_runtime if before else case.non_runtime).observation_files
        source = snapshot
        if self.historical:
            variant = "baseline" if before else self.mid
            source = (SOURCE_ROOT / case.system_id / variant / "source.json").as_posix()
        return snapshot, source, trace


def roster(root: Path) -> list[Pair]:
    audits = [
        CaseAudit.model_validate(record)
        for record in json.loads((root / INPUTS).read_bytes())["cases"]
    ]
    historical = {a.mutation_id: a for a in audits}
    reviewed = {**reviews(root), **reviews(root, SUPPLEMENT_PLAN)}
    profiles = {
        system: bool(
            load_non_runtime_evidence_profile(
                root / "cases/real-evidence.yaml", subject_id=system
            ).source_roots
        )
        for system in sorted({a.system_id for a in audits})
    }
    pairs = []
    for path in load_suite_definition(root / DESIGN / "master-suite.yaml").cases:
        case = load_case_definition(root / path)
        truth = load_ground_truth(root, case)
        old = historical.get(case.variant)
        revision = old.commit if old else truth.baseline.metadata.revision
        if not revision or truth.mutant_conformance.not_evaluable_contract_ids:
            raise ValueError(f"Unverified reference or labels for {case.variant}")
        pairs.append(
            Pair(case, revision, truth, old, reviewed.get(case.variant), profiles[case.system_id])
        )
    return pairs


@dataclass(frozen=True)
class Inputs:
    candidates: Candidates
    available: frozenset[Intent]

    def views(self, pair: Pair, role: Role) -> Iterator[Ablation]:
        return reconstruct_ablations(
            system_id=pair.case.system_id,
            variant="baseline" if role == "baseline" else pair.mid,
            revision=pair.pin,
            candidates=self.candidates,
            available=self.available,
        )

    def retain(self, ids: frozenset[str]) -> Inputs:
        # The frozen OTLP adapter maps each span independently. Apply the trace mask
        # to every support before fusion, including support for both endpoints.
        selected = []
        for c in self.candidates:
            if FAMILY[c.evidence[0].type] != Intent.OBSERVED:
                selected.append(c)
                continue
            kept = tuple(e for e in c.evidence if trace_id(e) in ids)
            if kept:
                selected.append(c.model_copy(update={"evidence": kept}))
        return Inputs(tuple(selected), self.available)


def trace_id(record: EvidenceRecord) -> str:
    prefix, sep, span = (record.locator or "").partition("/span:")
    if not sep or not span or not prefix.startswith("trace:"):
        raise ValueError("Runtime support lacks trace/span provenance")
    return prefix[6:]


def inputs(root: Path, pair: Pair, role: Role, profile: str = EXPANDED) -> Inputs:
    candidates = collect_evidence_candidates(root, pair.case, role=role)
    available = {Intent.DECLARED, Intent.OBSERVED}
    if profile == "original":
        if not pair.historical:
            raise ValueError("No original acquisition for an extension")
        if pair.original_source:
            available.add(Intent.POTENTIAL)
    elif profile == EXPANDED:
        if pair.historical:
            source = _expanded(root, pair.historical, role)
            if source is None:
                raise ValueError("Missing verified expanded source")
            candidates = (
                tuple(
                    c.model_copy(update={"evidence": records})
                    for c in candidates
                    if (
                        records := tuple(
                            e for e in c.evidence if FAMILY[e.type] != Intent.POTENTIAL
                        )
                    )
                )
                + source
            )
        available.add(Intent.POTENTIAL)
    else:
        raise ValueError(profile)
    return Inputs(candidates, frozenset(available))


@dataclass(frozen=True)
class Capture:
    sha256: str
    sizes: dict[str, int]

    @classmethod
    def read(cls, path: Path) -> Capture:
        raw = path.read_bytes()
        groups = Counter(
            span["traceId"]
            for rs in json.loads(raw)["resourceSpans"]
            for ss in rs["scopeSpans"]
            for span in ss["spans"]
        )
        if not groups or not all(groups):
            raise ValueError(f"Unusable trace IDs in {path}")
        return cls(hashlib.sha256(raw).hexdigest(), dict(sorted(groups.items())))

    def order(self, seed: int) -> list[str]:
        return sorted(
            self.sizes, key=lambda tid: (hashlib.sha256(f"{seed}/{tid}".encode()).digest(), tid)
        )

    def masks(
        self, percentages: list[int], seeds: list[int]
    ) -> Iterator[tuple[int, int, frozenset[str]]]:
        for seed in seeds:
            order = self.order(seed)
            for rate in percentages:
                count = (len(order) * rate + 50) // 100
                yield rate, seed, frozenset(order[:count])


def decide(
    view: ReconstructionResult,
    pair: Pair,
    scope: str,
    method: str,
    intent: Intent = Intent.STRUCTURAL,
) -> tuple[Assessment, ...]:
    evaluator = {METHODS[0]: naive_union, METHODS[1]: assess_document}[method]
    return evaluator(view, pair.truth.contracts, policy=Policy(intent=intent, scope_id=scope))


def signature(view: ReconstructionResult, decisions: tuple[Assessment, ...]) -> str:
    """Include identities, every support record and all decisions, excluding timing."""
    return fingerprint(
        [view.model_dump(mode="json"), [d.model_dump(mode="json") for d in decisions]]
    )


@dataclass
class Result:
    row: Row
    before: dict[str, Assessment]
    after: dict[str, Assessment]
    types: dict[str, str]
    targets: set[str]
    records: dict[str, EvidenceRecord]

    def metrics(self, kind: str = "") -> Row:
        return decision_metrics(
            [
                (key in self.targets, d)
                for key, d in self.after.items()
                if not kind or self.types[key] == kind
            ],
            self.records,
        )


def assess_pair(
    pair: Pair,
    left: Inputs,
    right: Inputs,
    profile: str,
    *,
    rate: int = 100,
    seed: int | None = None,
    run: int = 1,
    detail: bool = True,
) -> Iterator[Result]:
    truth = pair.truth
    expected = truth.oracle.expected_delta
    targets = pair.targets
    types = {c.id: c.type.value for c in truth.contracts.contracts}
    for a, b in zip(left.views(pair, "baseline"), right.views(pair, "mutant"), strict=True):
        if a.families != b.families:
            raise ValueError("Unmatched evidence selection")
        if rate != 100 and Intent.OBSERVED not in a.families:
            continue
        name = "+".join(LABEL[f] for f in a.families)
        common: Row = dict(
            system=pair.case.system_id,
            mutation=pair.mid,
            cohort="historical" if pair.historical else "extension",
            profile=profile,
            view=name,
            run=run,
            retention=rate,
            seed=seed,
            target_types="|".join(sorted({types[k] for k in targets})),
            unavailable="+".join(sorted({LABEL[f] for f in a.unavailable + b.unavailable})),
        )
        base, mut = a.reconstruction, b.reconstruction
        if base is None or mut is None:
            for method in METHODS:
                yield Result({**common, "method": method}, {}, {}, types, targets, {})
            continue
        scope = f"{pair.mid}/{profile}/{name}/{run}/{rate}/{seed}"
        comparison = evaluate_structural_detection(
            baseline=base.graph, observed=mut.graph, expected=expected
        )
        delta, scores = comparison.raw_graph_delta, comparison.overall
        common.update(
            structural_tp=scores.true_positive,
            structural_fp=scores.false_positive,
            structural_fn=scores.false_negative,
            added=edges(delta.added_relation_identities),
            lost=edges(delta.removed_relation_identities),
            additional=edges(delta.added_relation_identities - expected.added_relation_identities),
            added_nodes="|".join(sorted(delta.added_node_ids)),
            lost_nodes="|".join(sorted(delta.removed_node_ids)),
        )
        confirmed: set[RelationIdentity] = set()
        if detail:
            reference = evaluate_structural_detection(
                baseline=truth.baseline, observed=mut.graph, expected=expected
            )
            common.update(
                reference_tp=reference.overall.true_positive,
                reference_fp=reference.overall.false_positive,
                reference_fn=reference.overall.false_negative,
            )
            matched = pair.historical.matched_descriptors if pair.historical else True
            changes = attribute_changes(base, mut, truth.contracts, matched_descriptors=matched)
            confirmed.update(changes.confirmed_relation_declarations)
            for role, view in (("baseline", base), ("mutant", mut)):
                common[role + "_nodes"] = len(view.graph.nodes)
                common[role + "_edges"] = len(view.graph.relations)
                common[role + "_relations"] = edges(view.graph.relation_identities)
                common[role + "_reference_extra"] = edges(
                    view.graph.relation_identities - truth.baseline.relation_identities
                )
                common[role + "_reference_unseen"] = edges(
                    truth.baseline.relation_identities - view.graph.relation_identities
                )
        records = {
            e.fingerprint(): e for v in (base, mut) for s in v.relation_support for e in s.evidence
        }
        for method in METHODS:
            before = decide(base, pair, scope + "/baseline", method)
            after = decide(mut, pair, scope + "/mutant", method)
            old = {d.contract_id for d in before if d.verdict == Verdict.VIOLATED}
            current = {d.contract_id for d in after if d.verdict == Verdict.VIOLATED}
            new = current - old
            hit = targets <= new and scores.false_negative == 0
            row = dict(
                common,
                method=method,
                detected=hit,
                reference_match=targets <= current,
                newly_violated="|".join(sorted(new)),
                pre_existing="|".join(sorted(old)),
                persisting="|".join(sorted(old & current)),
                no_longer_violated="|".join(sorted(old - current)),
                contract_transition=targets <= new,
                paired_contract_tp=len(new & targets),
                paired_contract_fp=len(new - targets),
                paired_contract_fn=len(targets - new),
            )
            if detail:
                row["confirmed_declaration"] = (
                    hit and expected.added_relation_identities <= confirmed
                )
                row["confirmed_edges"] = edges(confirmed)
                if name == FULL and profile == EXPANDED:
                    row["baseline_signature"] = signature(base, before)
                    row["mutant_signature"] = signature(mut, after)
                    if pair.review:
                        claims = decide(mut, pair, scope + "/mutant", method, pair.review.intent)
                        row["review_intent"] = pair.review.intent.value
                        row["review_targets"] = "|".join(
                            sorted(
                                f"{d.contract_id}={d.verdict}"
                                for d in claims
                                if d.contract_id in targets
                            )
                        )
            yield Result(
                row,
                {d.contract_id: d for d in before},
                {d.contract_id: d for d in after},
                types,
                targets,
                records,
            )
