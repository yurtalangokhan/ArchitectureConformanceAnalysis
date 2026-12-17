"""Aggregate matched views without promoting repeated observations to mutations."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from itertools import product
from statistics import mean, median

from archdrift.analysis.ecac import Verdict
from archdrift.experiments.ecac import METHODS
from archdrift.experiments.evaluation import EXPANDED, FULL, Result, Row

COUNTS = (
    "total",
    "expected_violations",
    "expected_satisfactions",
    "definitive",
    "unknown_positive",
    "unknown_negative",
    "true_positive",
    "true_negative",
    "false_positive",
    "false_negative",
    "incorrect_satisfactions",
    "traceable_decisions",
)
KEYS = ("profile", "view", "method")
MEASURES = (
    "detection_rate",
    "incorrect_satisfaction_rate",
    "incorrect_violation_rate",
    "unknown_rate",
    "decision_coverage",
    "contract_recall",
    "structural_recall",
    "contract_f1",
    "structural_f1",
)


def grouped(rows: Iterable[Row], *keys: str) -> Iterator[tuple[Row, list[Row]]]:
    parts: dict[tuple[object, ...], list[Row]] = defaultdict(list)
    for row in rows:
        parts[tuple(row[k] for k in keys)].append(row)
    for values, group in parts.items():
        yield dict(zip(keys, values, strict=True)), group


def ratio(num: float, den: float) -> float | None:
    return num / den if den else None


def prf(prefix: str, tp: int, fp: int, fn: int) -> Row:
    return {
        prefix + "_precision": ratio(tp, tp + fp),
        prefix + "_recall": ratio(tp, tp + fn),
        prefix + "_f1": ratio(2 * tp, 2 * tp + fp + fn),
    }


def summarize(rows: list[Row], *, contracts_only: bool = False) -> Row:
    good = [r for r in rows if not r["unavailable"]]
    n = len(good)
    out: Row = {"eligible": len(rows), "available": n, "unavailable_count": len(rows) - n}
    if len({r["mutation"] for r in rows}) != len(rows):
        raise ValueError("Repeated mutation in a single analysis cell")
    if not n:
        return out

    def total(key: str) -> int:
        return sum(int(r[key]) for r in good)

    out.update({k: total(k) for k in COUNTS})
    out.update(
        prf("contract", total("true_positive"), total("false_positive"), total("false_negative"))
    )
    out.update(
        decision_coverage=ratio(total("definitive"), total("total")),
        unknown_rate=ratio(total("unknown_positive") + total("unknown_negative"), total("total")),
        incorrect_satisfaction_rate=ratio(
            total("incorrect_satisfactions"), total("expected_violations")
        ),
        incorrect_violation_rate=ratio(total("false_positive"), total("expected_satisfactions")),
        provenance_coverage=ratio(total("traceable_decisions"), total("definitive")),
        conditional_accuracy=ratio(
            total("true_positive") + total("true_negative"), total("definitive")
        ),
    )
    if contracts_only:
        return out
    for prefix in ("structural", "paired_contract", "reference"):
        if prefix + "_tp" not in good[0]:
            continue
        tp, fp, fn = (total(prefix + "_" + suffix) for suffix in ("tp", "fp", "fn"))
        out.update(
            {prefix + "_tp": tp, prefix + "_fp": fp, prefix + "_fn": fn, **prf(prefix, tp, fp, fn)}
        )
    out.update(
        detected=total("detected"),
        detection_rate=total("detected") / n,
        reference_matches=total("reference_match"),
        reference_match_rate=total("reference_match") / n,
        contract_transitions=total("contract_transition"),
    )
    if "confirmed_declaration" in good[0]:
        out["confirmed_declarations"] = total("confirmed_declaration")
        out["unconfirmed_hits"] = total("detected") - total("confirmed_declaration")
    return out


def flatten(result: Result) -> Row:
    row = result.row.copy()
    if result.after:
        row.update({k: v for k, v in result.metrics().items() if k in COUNTS})
        row.update(
            prf("contract", row["true_positive"], row["false_positive"], row["false_negative"])
        )
        row.update(
            prf("structural", row["structural_tp"], row["structural_fp"], row["structural_fn"])
        )
    return row


def aggregate(results: list[Result]) -> Iterator[Row]:
    rows = [flatten(r) for r in results]
    for key, group in grouped(rows, *KEYS):
        yield {**key, "scope": "all", "group": "all", **summarize(group)}
        for scope in ("system", "cohort"):
            for cell, part in grouped(group, scope):
                yield {**key, "scope": scope, "group": cell[scope], **summarize(part)}
        for kind in sorted({k for r in group for k in r["target_types"].split("|")}):
            subset = [r for r in group if kind in r["target_types"].split("|")]
            yield {**key, "scope": "target_type", "group": kind, **summarize(subset)}
    # Contract instances are partitioned by their own type, including non-targets.
    instances = []
    for result in results:
        for kind in sorted(set(result.types.values())):
            instances.append({**result.row, "kind": kind, **result.metrics(kind)})
    for key, group in grouped(instances, *KEYS, "kind"):
        kind = key.pop("kind")
        yield {
            **key,
            "scope": "contract_type",
            "group": kind,
            **summarize(group, contracts_only=True),
        }


def decisions(results: list[Result]) -> Iterator[Row]:
    for result in results:
        r = result.row
        for cid, d in result.after.items():
            left = result.before[cid]
            yield {
                **{k: r[k] for k in ("system", "mutation", *KEYS)},
                "contract": cid,
                "type": result.types[cid],
                "model_positive": cid in result.targets,
                "baseline": left.verdict,
                "mutant": d.verdict,
                "baseline_reason": left.reason,
                "mutant_reason": d.reason,
                "new_violation": left.verdict != Verdict.VIOLATED and d.verdict == Verdict.VIOLATED,
                "baseline_support": "|".join(left.support),
                "mutant_support": "|".join(d.support),
                "baseline_missing": "|".join(left.missing_nodes),
                "mutant_missing": "|".join(d.missing_nodes),
                "baseline_gap_count": len(left.gaps),
                "mutant_gap_count": len(d.gaps),
            }


def complementarity(rows: list[Row]) -> Iterator[Row]:
    for key, part in grouped(rows, "profile", "method"):
        hits: dict[str, set[str]] = {}
        for r in part:
            if r["unavailable"]:
                continue
            s = hits.setdefault(r["view"], set())
            if r["detected"]:
                s.add(r["mutation"])
        matched = {r["mutation"] for r in part if r["view"] == FULL and not r["unavailable"]}
        for name in hits:
            hits[name] &= matched
        singles = hits["Deployment"] | hits["Source"] | hits["Runtime"]
        for view, detected in hits.items():
            without = hits.get("+".join(k for k in FULL.split("+") if k != view), set())
            lost = hits[FULL] - detected
            gained = detected - hits[FULL]
            unique = hits[FULL] - without if "+" not in view else None
            yield {
                **key,
                "view": view,
                "matched": len(matched),
                "hits": len(detected),
                "detected_ids": "|".join(sorted(detected)),
                "full_only_count": len(lost),
                "full_only_ids": "|".join(sorted(lost)),
                "view_only_count": len(gained),
                "view_only_ids": "|".join(sorted(gained)),
                "lost_if_family_removed": len(unique) if unique is not None else None,
                "lost_ids": "|".join(sorted(unique)) if unique is not None else None,
                "full_without_singleton": len(hits[FULL] - singles),
                "full_without_singleton_ids": "|".join(sorted(hits[FULL] - singles)),
            }


def interval(blocks: list[tuple[int, int]]) -> tuple[float, float]:
    """Empirical inverse CDF interval, resampling three whole system blocks."""
    rates = sorted(
        sum(k for k, _ in sample) / sum(n for _, n in sample)
        for sample in product(blocks, repeat=len(blocks))
    )
    return rates[int(0.025 * len(rates))], rates[-1 - int(0.025 * len(rates))]


def paired(left: list[Row], right: list[Row]) -> Row:
    def index(rows: list[Row]) -> dict[str, Row]:
        indexed = {r["mutation"]: r for r in rows if not r["unavailable"]}
        if len(indexed) != sum(not r["unavailable"] for r in rows):
            raise ValueError("Duplicate paired unit")
        return indexed

    a, b = index(left), index(right)
    ids = sorted(a.keys() & b.keys())
    if not ids or any(a[i]["system"] != b[i]["system"] for i in ids):
        raise ValueError("Invalid paired comparison")
    systems = sorted({a[i]["system"] for i in ids})
    groups = [[i for i in ids if a[i]["system"] == system] for system in systems]
    x = [(sum(a[i]["detected"] for i in g), len(g)) for g in groups]
    y = [(sum(b[i]["detected"] for i in g), len(g)) for g in groups]
    diffs = [(v - u, n) for (u, n), (v, _) in zip(x, y, strict=True)]
    dx = sum(k for k, _ in diffs)
    signs = list(product((-1, 1), repeat=len(groups)))
    extreme = sum(
        abs(sum(s * k for s, (k, _) in zip(sign, diffs, strict=True))) >= abs(dx) for sign in signs
    )
    row: Row = dict(
        matched=len(ids),
        systems=len(groups),
        excluded_left=len(left) - len(ids),
        excluded_right=len(right) - len(ids),
        left_hits=sum(k for k, _ in x),
        right_hits=sum(k for k, _ in y),
        risk_difference=dx / len(ids),
        exact_system_flip_p=extreme / len(signs),
        assignments=len(signs),
        extreme=extreme,
    )
    for first, second, name in [
        (1, 1, "both"),
        (1, 0, "left_only"),
        (0, 1, "right_only"),
        (0, 0, "neither"),
    ]:
        cases = [i for i in ids if a[i]["detected"] == first and b[i]["detected"] == second]
        row[name] = len(cases)
        row[name + "_ids"] = "|".join(cases)
    for label, blocks in (("left", x), ("right", y), ("difference", diffs)):
        row[label + "_lo"], row[label + "_hi"] = interval(blocks)
    for system, (k, n) in zip(systems, diffs, strict=True):
        row["without_" + system] = ratio(dx - k, len(ids) - n)
        row["effect_" + system] = k / n
    # Resample whole systems, preserving each matched contract denominator.
    for metric, count, denominator in (
        ("incorrect_satisfaction_rate", "incorrect_satisfactions", "expected_violations"),
        ("incorrect_violation_rate", "false_positive", "expected_satisfactions"),
        ("contract_recall", "true_positive", "expected_violations"),
        ("decision_coverage", "definitive", "total"),
    ):
        if any(a[i][denominator] != b[i][denominator] for i in ids):
            raise ValueError("Different contract populations in a paired contrast")
        blocks = [
            (sum(b[i][count] - a[i][count] for i in g), sum(a[i][denominator] for i in g))
            for g in groups
        ]
        name = metric + "_difference"
        row[name] = ratio(sum(k for k, _ in blocks), sum(n for _, n in blocks))
        if all(n for _, n in blocks):
            row[name + "_lo"], row[name + "_hi"] = interval(blocks)
    row["unknown_rate_difference"] = -row["decision_coverage_difference"]
    return row


def comparisons(rows: list[Row]) -> Iterator[Row]:
    def block(profile: str, view: str, method: str) -> list[Row]:
        return [
            r for r in rows if (r["profile"], r["view"], r["method"]) == (profile, view, method)
        ]

    for view in sorted({r["view"] for r in rows}):
        for profile in ("original", EXPANDED):
            yield dict(
                contrast="method",
                profile=profile,
                view=view,
                method="both",
                left=METHODS[0],
                right=METHODS[1],
                **paired(*(block(profile, view, m) for m in METHODS)),
            )
        for method in METHODS:
            full = block(EXPANDED, FULL, method)
            current = block(EXPANDED, view, method)
            if view != FULL:
                yield dict(
                    contrast="view",
                    profile=EXPANDED,
                    view=view,
                    method=method,
                    left=view,
                    right=FULL,
                    **paired(current, full),
                )
            yield dict(
                contrast="profile",
                profile="matched",
                view=view,
                method=method,
                left="original",
                right=EXPANDED,
                **paired(
                    block("original", view, method),
                    [r for r in current if r["cohort"] == "historical"],
                ),
            )


def robustness(rows: list[Row]) -> tuple[list[Row], list[Row]]:
    seeds = []
    original = {
        (key["view"], key["method"]): {r["mutation"]: r["detected"] for r in part}
        for key, part in grouped((r for r in rows if r["retention"] == 100), "view", "method")
    }
    for key, part in grouped(rows, "view", "method", "retention", "seed"):
        baseline = original[key["view"], key["method"]]
        hits = {r["mutation"] for r in part if r["detected"]}
        if {r["mutation"] for r in part} != baseline.keys():
            raise ValueError("Incomplete trace-retention condition")
        full = {mid for mid, detected in baseline.items() if detected}
        seeds.append(
            {
                **key,
                **summarize(part),
                "lost_ids": "|".join(sorted(full - hits)),
                "gained_ids": "|".join(sorted(hits - full)),
                "detection_difference": (len(hits) - len(full)) / len(part),
            }
        )
    bands = []
    for group, part in grouped(seeds, "view", "method", "retention"):
        summary: Row = {**group, "conditions": len(part)}
        for metric in ("detected", "incorrect_satisfactions", "definitive", *MEASURES):
            values = [r[metric] for r in part if r[metric] is not None]
            for label, fn in (("median", median), ("min", min), ("max", max), ("mean", mean)):
                summary[metric + "_" + label] = fn(values) if values else None
        bands.append(summary)
    return seeds, bands
