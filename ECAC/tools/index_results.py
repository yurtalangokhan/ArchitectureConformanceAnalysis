"""Build the public per-system index from the historical and paired releases."""

import argparse
import csv
from io import StringIO
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
CURRENT = "study/evaluation-v1"
SYSTEMS = {
    "astronomy-shop": "OpenTelemetry Astronomy Shop",
    "eshop": ".NET eShop",
    "teastore": "TeaStore",
}
FULL = "Source+Deployment+Runtime"
type Row = dict[str, str]


def records(file: str, **filters: str) -> dict[str, Row]:
    """Select one row per mutation. Repeats and ablations must never silently replace it."""
    rows: dict[str, Row] = {}
    with (RESULTS / file).open(encoding="utf-8", newline="") as stream:
        for r in csv.DictReader(stream):
            if all(r[k] == v for k, v in filters.items()):
                mid = r.get("mutation") or r["mutation_id"]
                if mid in rows:
                    raise ValueError(f"Duplicate {mid} in {file}")
                rows[mid] = r
    return rows


def join_releases() -> dict[str, list[Row]]:
    catalog = records(f"{CURRENT}/mutation-catalog.csv")
    pooled = records("real-experiments/master/suite-summary.csv", evidence_mode="FUSED")
    paired = records("study/baseline-v1/paired-mutation-summary.csv", mode="FUSED")
    expanded = records("study/ablation-v1/ablations.csv", profile="expanded-v1", view=FULL)
    baseline, mutant = (
        records(f"{CURRENT}/evidence-inventory.csv", role=role) for role in ("baseline", "mutant")
    )
    union, ecac = (
        records(
            f"{CURRENT}/per-mutation.csv",
            method=method,
            profile="expanded-v1",
            view=FULL,
            run="1",
            retention="100",
        )
        for method in ("Naive Union", "ECAC")
    )
    original = {mid for mid, r in catalog.items() if r["status"] == "historical"}
    if not original == pooled.keys() == paired.keys() == expanded.keys():
        raise ValueError("Historical cohorts disagree")
    if any(data.keys() != catalog.keys() for data in (baseline, mutant, union, ecac)):
        raise ValueError("Missing or extra paired cases")
    groups: dict[str, list[Row]] = {system: [] for system in SYSTEMS}
    for mid, spec in sorted(catalog.items()):
        system = spec["system"]
        a, b = union[mid], ecac[mid]
        if any(data[mid]["system"] != system for data in (baseline, mutant, union, ecac)):
            raise ValueError(f"Inconsistent system for {mid}")
        row = dict(
            system=system,
            mutation=mid,
            cohort=a["cohort"],
            additions=spec["additions"],
            removals=spec["removals"],
            targets=spec["violations"],
            pooled_fused="",
            paired_original="",
            paired_expanded="",
        )
        if mid in original:
            old = pooled[mid]
            expected = set(old["expected_violations"].split(";"))
            if (
                old["system_id"] != system
                or paired[mid]["system"] != system
                or expected != set(spec["violations"].split("|"))
                or paired[mid]["comparable"] != "True"
                or expanded[mid]["comparable"] != "True"
            ):
                raise ValueError(f"Incompatible historical entry for {mid}")
            row.update(
                pooled_fused=str(expected <= set(old["detected_violations"].split(";"))),
                paired_original=paired[mid]["observed_match"],
                paired_expanded=expanded[mid]["detected"],
            )
        for name, record in (("naive_union", a), ("ecac", b)):
            for field in (
                "detected",
                "reference_match",
                "confirmed_declaration",
                "definitive",
                "total",
            ):
                row[f"{name}_{field}"] = record[field]
        row.update(
            case=spec["case"],
            oracle=spec["oracle"],
            patch=spec["patch"],
            baseline_trace=baseline[mid]["runtime"],
            mutant_trace=mutant[mid]["runtime"],
        )
        groups[system].append(row)
    return groups


def page(system: str, rows: list[Row]) -> str:
    lines = [
        f"# {SYSTEMS[system]}",
        "",
        "[Study report](../report.md) · [All experiments](../README.md) · "
        "[Download the combined CSV](mutations.csv) · "
        f"[Original cohort](../real-experiments/{system}/suite-report.md)",
        "",
        "Each row represents one controlled mutation. Select its ID to inspect the case, "
        "or its change to read the oracle. A dash means the mutation was outside that release.",
        "",
        "| Mutation | Intended change | Pooled | Paired | Expanded source | Naive Union | ECAC |",
        "|---|---|---|---|---|---|---|",
    ]
    fields = (
        "pooled_fused",
        "paired_original",
        "paired_expanded",
        "naive_union_detected",
        "ecac_detected",
    )
    for r in rows:
        operation = "Add" if r["additions"] else "Remove"
        edits = (r["additions"] or r["removals"]).replace("|", "<br>")
        cells = [
            f"[{r['mutation']}](../../{r['case']})",
            f"[{operation} {edits}](../../{r['oracle']})",
        ]
        cells.extend({"True": "Hit", "False": "Miss", "": "—"}[r[k]] for k in fields)
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "The first three columns of outcomes cover the original cohort. They show pooled "
            "target matches, paired changes and paired changes with expanded source analysis. "
            "The last two columns cover all mutations. Both methods require every expected "
            "edit and every target violation newly observed relative to baseline.",
            "",
            "The CSV separates reference matches, paired hits and confirmed declarations for "
            "both methods. It also lists repository paths for patches and both trace roles. "
            "See the [data guide](../README.md) for scoring rules and supporting analyses.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on missing or stale indexes")
    args = parser.parse_args()
    for system, rows in join_releases().items():
        buffer = StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        for name, content in (
            ("README.md", page(system, rows)),
            ("mutations.csv", buffer.getvalue()),
        ):
            path = RESULTS / system / name
            if args.check:
                if not path.is_file() or path.read_text(encoding="utf-8") != content:
                    raise SystemExit(f"Run python tools/index_results.py to refresh {path}")
            else:
                path.parent.mkdir(exist_ok=True)
                path.write_text(content, encoding="utf-8", newline="\n")
        print(system, len(rows), "mutations")


if __name__ == "__main__":
    main()
