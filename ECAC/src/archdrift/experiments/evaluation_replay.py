"""Produce the primary paired ledgers and a distinct, trace-masked sensitivity analysis."""

import csv
import json
from collections.abc import Iterable
from pathlib import Path

from archdrift.analysis.ecac import FAMILY, Intent
from archdrift.experiments.evaluation import (
    EXPANDED,
    FULL,
    ROLES,
    Capture,
    Inputs,
    Pair,
    Result,
    Row,
    assess_pair,
    encode,
    inputs,
    trace_id,
)
from archdrift.experiments.evaluation_metrics import (
    aggregate,
    comparisons,
    complementarity,
    decisions,
    flatten,
    robustness,
)


def table(path: Path, data: Iterable[Row]) -> None:
    rows = list(data)
    if not rows:
        raise ValueError(f"Empty table {path}")
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def document(path: Path, data: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(
            json.dumps(data, sort_keys=True, indent=2, allow_nan=False, ensure_ascii=False) + "\n"
        )


def derive(
    out: Path, captures: dict[str, Capture], plan: Row
) -> dict[tuple[str, int, int], frozenset[str]]:
    """Lossless selection vectors, keyed by the immutable capture rather than by case."""
    folder = out / "derived"
    folder.mkdir()
    inventory = []
    masks = {}
    with (folder / "trace-masks.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        for digest, capture in sorted({c.sha256: c for c in captures.values()}.items()):
            ids = list(capture.sizes)
            positions = {tid: i for i, tid in enumerate(ids)}
            selections: Row = {
                "sha256": digest,
                "trace_ids": ids,
                "spans": [capture.sizes[i] for i in ids],
                "keep": {},
            }
            conditions: list[tuple[int, int | None, frozenset[str]]] = [(100, None, frozenset(ids))]
            conditions.extend(capture.masks(plan["percentages"][1:], plan["seeds"]))
            for rate, seed, kept in conditions:
                inventory.append(
                    dict(
                        sha256=digest,
                        retention=rate,
                        seed=seed,
                        traces=len(ids),
                        retained_traces=len(kept),
                        spans=sum(capture.sizes.values()),
                        retained_spans=sum(capture.sizes[i] for i in kept),
                    )
                )

                if seed is not None:
                    selections["keep"][f"{seed}/{rate}"] = sorted(positions[i] for i in kept)
                    masks[digest, rate, seed] = kept
            stream.write(encode(selections) + "\n")
    table(folder / "trace-retention.csv", inventory)
    return masks


def check_mask_support(values: Inputs, capture: Capture) -> None:
    if any(
        trace_id(e) not in capture.sizes
        for c in values.candidates
        for e in c.evidence
        if FAMILY[e.type] == Intent.OBSERVED
    ):
        raise ValueError("Runtime support cannot be assigned to the frozen trace mask")


def compact(result: Result) -> Row:
    row = flatten(result)
    for k in (
        "baseline_relations",
        "mutant_relations",
        "review_targets",
        "review_intent",
        "confirmed_declaration",
        "confirmed_edges",
        "baseline_signature",
        "mutant_signature",
    ):
        row.pop(k, None)
    return {
        k: v
        for k, v in row.items()
        if ("reference_" not in k or k == "reference_match")
        and k not in ("baseline_nodes", "mutant_nodes", "baseline_edges", "mutant_edges")
    }


def replay(
    root: Path, out: Path, pairs: list[Pair], captures: dict[str, Capture], plan: Row
) -> list[Row]:
    masks = derive(out, captures, plan)
    primary: list[Result] = []
    sensitivity: list[Row] = []
    for pair in pairs:
        print(pair.mid, flush=True)
        if pair.historical:
            primary.extend(
                assess_pair(
                    pair,
                    inputs(root, pair, "baseline", "original"),
                    inputs(root, pair, "mutant", "original"),
                    "original",
                )
            )
        base = inputs(root, pair, "baseline")
        mutant = inputs(root, pair, "mutant")
        actual = list(assess_pair(pair, base, mutant, EXPANDED))
        primary.extend(actual)
        sensitivity.extend(compact(r) for r in actual if "Runtime" in r.row["view"])
        left, right = (captures[pair.files(role)[2]] for role in ROLES)
        check_mask_support(base, left)
        check_mask_support(mutant, right)
        for rate in plan["percentages"][1:]:
            for seed in plan["seeds"]:
                before = base.retain(masks[left.sha256, rate, seed])
                after = mutant.retain(masks[right.sha256, rate, seed])
                sensitivity.extend(
                    compact(r)
                    for r in assess_pair(
                        pair, before, after, EXPANDED, rate=rate, seed=seed, detail=False
                    )
                )
    rows = [flatten(r) for r in primary]
    table(out / "ablations.csv", rows)
    table(
        out / "per-mutation.csv",
        (r for r in rows if r["profile"] == EXPANDED and r["view"] == FULL),
    )
    table(out / "contract-decisions.csv", decisions(primary))
    witnesses = {
        key: r.records[key].model_dump(mode="json", exclude_none=True)
        for r in primary
        for d in [*r.before.values(), *r.after.values()]
        for key in d.support
    }
    document(out / "witnesses.json", witnesses)
    table(out / "metrics.csv", aggregate(primary))
    table(out / "complementarity.csv", complementarity(rows))
    table(out / "paired-comparisons.csv", comparisons(rows))
    table(out / "robustness-pairs.csv", sensitivity)
    seeds, summary = robustness(sensitivity)
    table(out / "robustness.csv", seeds)
    table(out / "robustness-summary.csv", summary)
    return rows
