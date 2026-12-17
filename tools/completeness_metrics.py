"""Compare like-for-like decisions and score only explicitly labelled populations."""

from collections import Counter
from collections.abc import Iterator
from itertools import combinations, product
from pathlib import Path

import yaml
from completeness_evaluation import CLOSED, ECAC, NAIVE, PARTIAL, WITNESS, Records, read
from completeness_pins import DESIGN, PRIOR, ROOT

from archdrift.analysis.ecac import Intent, Verdict
from archdrift.analysis.metrics import decision_metrics
from archdrift.experiments.evaluation import EXPANDED, FULL, Pair, Row
from archdrift.experiments.evaluation_metrics import grouped, prf, ratio
from archdrift.experiments.evaluation_replay import document, table

UNIT = ("system", "mutation", "role", "view", "intent", "type", "contract")
UNKNOWN = Verdict.UNKNOWN


def strata(rows: list[Row]) -> Iterator[tuple[Row, list[Row]]]:
    yield dict(stratum="all", group="all"), rows
    for field in ("system", "type"):
        for key, part in grouped(rows, field):
            yield dict(stratum=field, group=key[field]), part


def comparisons(out: Path, ledger: list[Row]) -> None:
    contrasts = []
    coverage_rows = []
    transitions = []
    for key, part in grouped(ledger, *UNIT):
        by = {r["method"]: r for r in part}
        if len(by) != len(part):
            raise ValueError("Duplicate method within contract unit")
        if key["intent"] == Intent.STRUCTURAL or key["view"] == "Bounded":
            for left, right in combinations(by, 2):
                a, b = by[left], by[right]
                contrasts.append(
                    dict(
                        **key,
                        left=left,
                        right=right,
                        before=a["verdict"],
                        after=b["verdict"],
                        left_reason=a["reason"],
                        right_reason=b["reason"],
                        same=a["verdict"] == b["verdict"],
                    )
                )
        if key["view"] == FULL and key["intent"] == Intent.DECLARED:
            coverage_rows.append(dict(**key))
        if key["view"] != "Bounded" and key["intent"] != Intent.STRUCTURAL:
            continue
        for method in (CLOSED, PARTIAL):
            if method not in by:
                continue
            a, b = by[ECAC], by[method]
            label = b.get("_label")
            changed = a["verdict"] != b["verdict"]
            transitions.append(
                dict(
                    **key,
                    method=method,
                    scope=b["scope"],
                    before=a["verdict"],
                    after=b["verdict"],
                    witness_only=by[WITNESS]["verdict"],
                    support=b["proof_refs"],
                    changed=changed,
                    certified_absence=b["certified_absence"],
                    label=label,
                    correct=None
                    if label is None or b["verdict"] == UNKNOWN
                    else label == b["verdict"],
                    conflict=b["reason"] == "CONFLICT",
                )
            )
    eligible = {
        (r["mutation"], r["role"], r["contract"]) for r in transitions if r["view"] == "Bounded"
    }
    for r in coverage_rows:
        r["eligible"] = (r["mutation"], r["role"], r["contract"]) in eligible
        r["basis"] = (
            "Every obligation within the finite language"
            if r["eligible"]
            else "No descriptor authority or a required selector lies outside the language"
        )
    table(out / "scope-eligibility.csv", coverage_rows)
    table(out / "verdict-transitions.csv", transitions)
    table(out / "method-disagreements.csv", (r for r in contrasts if not r["same"]))
    agreement = []
    for key, part in grouped(contrasts, "role", "intent", "left", "right"):
        for v, items in [({"view": "stacked views"}, part), *grouped(part, "view")]:
            if key["intent"] == Intent.DECLARED and v["view"] == "stacked views":
                continue
            for level, cell in strata(items):
                same = sum(r["same"] for r in cell)
                agreement.append(
                    {
                        **key,
                        **v,
                        **level,
                        "decisions": len(cell),
                        "same": same,
                        "different": len(cell) - same,
                        "agreement": same / len(cell),
                    }
                )
    table(out / "method-agreement.csv", agreement)
    impacts = []
    for key, part in grouped(transitions, "view", "role", "method"):
        sets = [("all", part)]
        if key["view"] == "Bounded":
            sets.append(("reviewed targets", [r for r in part if r["label"] is not None]))
        for population, cell in sets:
            n = len(cell)
            if not n:
                continue
            before = sum(r["before"] != UNKNOWN for r in cell)
            after = sum(r["after"] != UNKNOWN for r in cell)
            impacts.append(
                dict(
                    **key,
                    population=population,
                    total=n,
                    before=before,
                    after=after,
                    coverage_before=before / n,
                    coverage_after=after / n,
                    coverage_change=(after - before) / n,
                    unknown_to_sat=sum(
                        r["before"] == UNKNOWN and r["after"] == Verdict.SATISFIED for r in cell
                    ),
                    unknown_to_viol=sum(
                        r["before"] == UNKNOWN and r["after"] == Verdict.VIOLATED for r in cell
                    ),
                    conflicts=sum(r["conflict"] for r in cell),
                    differs_from_witness=sum(r["after"] != r["witness_only"] for r in cell),
                    changed_correct=sum(r["changed"] and r["correct"] is True for r in cell),
                    changed_incorrect=sum(r["changed"] and r["correct"] is False for r in cell),
                    changed_unlabelled=sum(r["changed"] and r["label"] is None for r in cell),
                )
            )
    table(out / "completeness-impact.csv", impacts)


def label_and_detect(rows: list[Row], pairs: list[Pair]) -> None:
    """paired evaluation edits are immutable. Recompute the verdict part of the paired endpoint."""
    targets = {p.mid: p.targets for p in pairs}
    reviews = yaml.safe_load((ROOT / DESIGN / "declaration-review.yaml").read_bytes())
    specs = {r["mutation"]: r for r in read(ROOT / PRIOR / "mutation-catalog.csv")}
    for mid, review in reviews.items():
        if (
            review["edit"]
            not in (ROOT / specs[mid]["patch"]).read_text(encoding="utf-8").splitlines()
            or review["contract"] not in targets[mid]
            or review["required"] != bool(specs[mid]["removals"])
        ):
            raise ValueError(f"Unanchored review {mid}")
    reference = {
        (r["mutation"], r["view"], r["method"]): r
        for r in read(ROOT / PRIOR / "ablations.csv")
        if r["profile"] == EXPANDED
    }
    for r in rows:
        if (
            r["view"] == "Bounded"
            and reviews.get(r["mutation"], {}).get("contract") == r["contract"]
        ):
            # Author labels derived from the signed literal edit and original policy,
            # never from decisions, slices or their reconstruction.
            r["_label"] = Verdict.VIOLATED if r["role"] == "mutant" else Verdict.SATISFIED
        elif r["role"] == "mutant" and r["intent"] == Intent.STRUCTURAL:
            r["_label"] = (
                Verdict.VIOLATED if r["contract"] in targets[r["mutation"]] else Verdict.SATISFIED
            )
    for key, part in grouped(
        (r for r in rows if r["intent"] == Intent.STRUCTURAL), "mutation", "view", "method"
    ):
        mid, view, method = key.values()
        before, after = (
            {r["contract"] for r in part if r["role"] == role and r["verdict"] == Verdict.VIOLATED}
            for role in ("baseline", "mutant")
        )
        prior = reference[mid, view, method if method in (NAIVE, ECAC) else ECAC]
        hit = targets[mid] <= after - before and int(prior["structural_fn"]) == 0
        if method in (NAIVE, ECAC) and hit != (prior["detected"] == "True"):
            raise ValueError("paired evaluation paired endpoint changed")
        for r in part:
            if r["role"] == "mutant":
                r["_hit"] = hit


def describe(rows: list[Row]) -> Row:
    known = [r for r in rows if r["verdict"] != UNKNOWN]
    n = len(rows)
    counts = Counter(r["verdict"] for r in rows)
    return dict(
        decisions=n,
        satisfied=counts[Verdict.SATISFIED],
        violated=counts[Verdict.VIOLATED],
        unknown=counts[UNKNOWN],
        definitive=len(known),
        decision_coverage=len(known) / n,
        unknown_rate=counts[UNKNOWN] / n,
        positive_support=sum(bool(r["positive_refs"]) for r in known),
        certified_absences=sum(r["certified_absence"] for r in known),
        traceable_decisions=sum(r["located"] for r in known),
        provenance_completeness=ratio(sum(r["located"] for r in known), len(known)),
    )


def score(rows: list[Row], records: Records) -> Row:
    metric: Row = decision_metrics(
        [(r["_label"] == Verdict.VIOLATED, r["_decision"]) for r in rows], records
    )
    tp, fp, fn = (metric[k] for k in ("true_positive", "false_positive", "false_negative"))
    metrics = prf("contract", tp, fp, fn)
    for key in ("precision", "recall", "f1"):
        metric[key] = metrics["contract_" + key]
    return {
        **describe(rows),
        **metric,
        "selective_risk": ratio(metric["incorrect_satisfactions"] + fp, metric["definitive"]),
    }


def performance(out: Path, rows: list[Row], records: Records) -> list[Row]:
    results = []
    risk = []
    for key, part in grouped(rows, "role", "view", "intent", "method"):
        if key["intent"] != Intent.STRUCTURAL and key["view"] != "Bounded":
            continue
        for level, cell in strata(part):
            summary = {**key, **level, **describe(cell)}
            if key["intent"] == Intent.STRUCTURAL and key["role"] == "mutant":
                summary.update(score(cell, records))
                if level["stratum"] != "type":
                    hits = {r["mutation"]: r["_hit"] for r in cell}
                    summary.update(
                        mutations=len(hits),
                        detected=sum(hits.values()),
                        detection_rate=sum(hits.values()) / len(hits),
                    )
            results.append(summary)
            if (
                level["stratum"] == "all"
                and key["role"] == "mutant"
                and key["intent"] == Intent.STRUCTURAL
            ):
                risk.append(dict(summary, population="structural"))
    table(out / "witness-only-comparison.csv", results)
    reviewed = [r for r in rows if r["view"] == "Bounded" and "_label" in r]
    for key, part in grouped(reviewed, "role", "method"):
        risk.append(
            dict(
                key,
                view="Bounded",
                population="reviewed targets",
                intent=Intent.DECLARED,
                **score(part, records),
            )
        )
    table(out / "risk-coverage.csv", risk)
    return risk


def loss(row: Row, fs: int, fv: int, u: int) -> int:
    return int(
        row["incorrect_satisfactions"] * fs + row["false_positive"] * fv + row["unknown"] * u
    )


def utility(out: Path, plan: Row, risk: list[Row]) -> list[Row]:
    scenarios = []
    grid = []
    for key, part in grouped(risk, "population", "role", "view"):
        for name, costs in plan["hypothetical_costs"].items():
            for r in part:
                value = loss(r, *costs)
                scenarios.append(
                    dict(
                        **key,
                        method=r["method"],
                        scenario=name,
                        c_fs=costs[0],
                        c_fv=costs[1],
                        c_u=costs[2],
                        false_sat=r["incorrect_satisfactions"],
                        false_viol=r["false_positive"],
                        unknown=r["unknown"],
                        loss=value,
                        decisions=r["total"],
                        mean_loss=value / r["total"],
                    )
                )
        for fs, fv, u in product(
            *(plan["grid"][k] for k in ("false_satisfaction", "false_violation", "unknown"))
        ):
            values = {r["method"]: loss(r, fs, fv, u) for r in part}
            grid.append(
                dict(
                    **key,
                    c_fs=fs,
                    c_fv=fv,
                    c_u=u,
                    **values,
                    minima="|".join(m for m, v in values.items() if v == min(values.values())),
                    ecac_minus_union=values[ECAC] - values[NAIVE],
                    certified_minus_witness=values[CLOSED] - values[WITNESS],
                )
            )
    table(out / "decision-utility.csv", scenarios)
    table(out / "cost-sensitivity.csv", grid)
    return scenarios


def intent_outputs(out: Path, rows: list[Row], records: Records) -> None:
    intents = []
    provenance = []
    inventory = {
        (r["mutation"], r["role"]): r for r in read(ROOT / PRIOR / "evidence-inventory.csv")
    }
    gaps = []
    for key, part in grouped(rows, "role", "view", "intent", "method"):
        for level, cell in strata(part):
            summary = describe(cell)
            provenance.append({**key, **level, **summary})
            if key["view"] in (FULL, "Bounded"):
                intents.append({**key, **level, **summary})
        for r in part:
            if r["verdict"] == UNKNOWN:
                item = inventory[r["mutation"], r["role"]]
                gaps.append(
                    {
                        **key,
                        **{
                            k: r[k]
                            for k in (
                                "system",
                                "mutation",
                                "contract",
                                "type",
                                "reason",
                                "missing_nodes",
                                "gap_families",
                                "gaps",
                            )
                        },
                        "unresolved_in_role_scan": item["unresolved"],
                        "acquisition": item["source_acquisition"],
                    }
                )
    table(out / "provenance-analysis.csv", provenance)
    table(out / "intent-analysis.csv", intents)
    table(out / "evidence-gap-analysis.csv", gaps)
    reviews = yaml.safe_load((ROOT / DESIGN / "declaration-review.yaml").read_bytes())
    cases = {k: v for k, v in reviews.items() if v["required"]}
    selected = [
        r
        for r in rows
        if r["view"] in (FULL, "Bounded")
        and cases.get(r["mutation"], {}).get("contract") == r["contract"]
    ]
    removals = []
    for key, part in grouped(selected, "mutation", "contract", "view", "intent", "method"):
        row = dict(key, edit=cases[key["mutation"]]["edit"])
        for r in part:
            for field in ("verdict", "reason", "scope", "positive_refs", "proof_refs"):
                row[r["role"] + "_" + field] = r[field]
        removals.append(row)
    table(out / "removal-analysis.csv", removals)
    refs = {ref for r in selected for ref in r["_decision"].support}
    document(
        out / "removal-witnesses.json",
        dict(
            review=cases,
            records={k: records[k].model_dump(mode="json", exclude_none=True) for k in refs},
        ),
    )
