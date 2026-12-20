"""Compare two private declaration reviews before importing a single completed CSV."""

import argparse
import csv
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from report_evaluation import write
from supplementary_artifacts import check
from supplementary_validation import HUMAN, SAT, VIOL, by_id, submitted

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import Row
from archdrift.experiments.evaluation_replay import document, table

UNRESOLVED = "UNRESOLVED"
LABELS = (SAT, VIOL, UNRESOLVED)
PROMPT = ("validation_id", "system", "revision", "contract", "artifact", "sha256", "location")
FINDING = ("decision", "rationale", "source")
PAIR = (*PROMPT, "decision_a", "rationale_a", "decision_b", "rationale_b")
COMPLETED = "declarations-completed.csv"
type Reviews = dict[str, Row]


def extract_csv(path: Path, dest: Path) -> None:
    """Handle a CSV saved by Excel as one shared-string cell per record in column A."""
    with zipfile.ZipFile(path) as book:
        check(
            len(ET.fromstring(book.read("xl/workbook.xml")).findall(".//{*}sheet")) == 1,
            "Expected a single review sheet",
        )
        strings = [
            "".join(node.itertext()) for node in ET.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
        with dest.open("x", encoding="utf-8", newline="") as stream:
            for i, row in enumerate(sheet.findall(".//{*}sheetData/{*}row"), 1):
                cells = row.findall("{*}c")
                check(
                    len(cells) == 1
                    and cells[0].get("r") == f"A{i}"
                    and cells[0].get("t") == "s"
                    and cells[0].find("{*}f") is None,
                    f"Expected one CSV text cell at A{i}",
                )
                n = int(cells[0].findtext("{*}v", ""))
                check(0 <= n < len(strings), f"Invalid text index at A{i}")
                record = next(csv.reader([strings[n]], strict=True))
                check(len(record) == len(PROMPT + FINDING), f"Invalid CSV record at A{i}")
                stream.write(strings[n] + "\n")


def reviewer(path: Path, prompts: Reviews) -> Reviews:
    if zipfile.is_zipfile(path):
        with tempfile.TemporaryDirectory() as scratch:
            extracted = Path(scratch) / "review.csv"
            extract_csv(path, extracted)
            rows = submitted(extracted, set(prompts))
    else:
        rows = submitted(path, set(prompts))
    for uid, row in rows.items():
        check(row["source"] == HUMAN[1], f"Expected independent review for {uid}")
        check(
            row.keys() == prompts[uid].keys() and all(row[k] == prompts[uid][k] for k in PROMPT),
            f"Changed blind prompt for {uid}",
        )
    return rows


def agreement(a: Reviews, b: Reviews) -> Row:
    """Count each blind query once, including explicit abstentions as a third category."""
    check(bool(a) and a.keys() == b.keys(), "Expected a complete nonempty pair of reviews")
    pairs = Counter((a[k]["decision"], b[k]["decision"]) for k in a)
    matrix = {x: {y: pairs[x, y] for y in LABELS} for x in LABELS}
    left = {x: sum(matrix[x].values()) for x in LABELS}
    right = {y: sum(matrix[x][y] for x in LABELS) for y in LABELS}
    n = len(a)
    matches = sum(pairs[x, x] for x in LABELS)
    expected = sum(left[x] * right[x] for x in LABELS)
    both = pairs[UNRESOLVED, UNRESOLVED]
    return dict(
        matched=n,
        matches=matches,
        raw_agreement=matches / n,
        expected_agreement=expected / (n * n),
        kappa=(n * matches - expected) / (n * n - expected) if expected != n * n else None,
        reviewer_a=left,
        reviewer_b=right,
        confusion_matrix=matrix,
        disagreement_count=n - matches,
        unresolved_count=left[UNRESOLVED] + right[UNRESOLVED] - both,
        both_unresolved=both,
    )


def report(out: Path, stats: Row) -> None:
    document(out / "agreement.json", stats)
    matrix, a, b = stats["confusion_matrix"], stats["reviewer_a"], stats["reviewer_b"]
    table(out / "confusion-matrix.csv", [dict(reviewer_a=x, **matrix[x]) for x in LABELS])
    lines = [
        "| A rows, B columns | " + " | ".join(LABELS) + " | A total |",
        "|---|---:|---:|---:|---:|",
        *(
            f"| {x} | " + " | ".join(str(matrix[x][y]) for y in LABELS) + f" | {a[x]} |"
            for x in LABELS
        ),
        "| B total | " + " | ".join(str(b[y]) for y in LABELS) + f" | {stats['matched']} |",
    ]
    matrix_text = "\n".join(lines)
    kappa = stats["kappa"]
    value = f"{kappa:.4f}" if kappa is not None else "undefined (expected agreement is 100%)"
    write(
        out / "agreement.md",
        f"""# Declaration agreement before reconciliation

The reviewers agreed on {stats["matches"]}/{stats["matched"]} distinct queries
({stats["raw_agreement"]:.2%} raw agreement). Expected agreement from the marginal
distributions was {stats["expected_agreement"]:.2%}. Unweighted Cohen’s κ is {value}.

{matrix_text}

Decisions differed on {stats["disagreement_count"]} queries. At least one reviewer
reported UNRESOLVED on {stats["unresolved_count"]} queries, including
{stats["both_unresolved"]} where both did. This category counts toward agreement
but supplies no definitive label. The two counts can overlap.

Each validation_id contributes once. With a small sample, interpret κ alongside the
category totals. Agreement alone cannot establish accuracy or reviewer independence.
""",
    )


def compare(
    template: Path, first: Path, second: Path, out: Path, resolutions: Path | None = None
) -> Row:
    check(not first.samefile(second), "Supply two distinct reviewer files")
    prompts = by_id(template, "validation_id")
    for uid, row in prompts.items():
        check(
            row.keys() == set(PROMPT + FINDING) and not any(row[k] for k in FINDING),
            f"Expected a blank blind prompt for {uid}",
        )
    a, b = reviewer(first, prompts), reviewer(second, prompts)
    stats = agreement(a, b)
    stats["input_sha256"] = dict(
        template=sha(template), reviewer_a=sha(first), reviewer_b=sha(second)
    )
    splits = {
        uid: dict(
            {k: prompts[uid][k] for k in PROMPT},
            decision_a=a[uid]["decision"],
            rationale_a=a[uid]["rationale"],
            decision_b=b[uid]["decision"],
            rationale_b=b[uid]["rationale"],
        )
        for uid in sorted(prompts)
        if a[uid]["decision"] != b[uid]["decision"]
    }
    resolved = submitted(resolutions, set(splits))
    for uid, row in resolved.items():
        check(all(row.get(k) == v for k, v in splits[uid].items()), f"Changed review pair {uid}")

    out.mkdir(parents=True, exist_ok=True)
    for name in (
        "agreement.json",
        "agreement.md",
        "confusion-matrix.csv",
        "disagreements.csv",
        "reconciliation-template.csv",
        COMPLETED,
    ):
        check(not (out / name).exists(), f"Use a fresh output, {out / name} already exists")
    report(out, stats)
    if splits:
        table(out / "disagreements.csv", splits.values())
        table(
            out / "reconciliation-template.csv",
            [dict(r, decision="", rationale="", source="") for r in splits.values()],
        )
        if not resolved:
            return stats
    else:
        write(out / "disagreements.csv", ",".join(PAIR))
        write(out / "reconciliation-template.csv", ",".join(PAIR + FINDING))

    completed = []
    for uid in sorted(prompts):
        if uid in resolved:
            finding = {k: resolved[uid][k] for k in FINDING}
        else:
            finding = dict(
                decision=a[uid]["decision"],
                rationale=f"[A] {a[uid]['rationale']} | [B] {b[uid]['rationale']}",
                source=a[uid]["source"],
            )
        completed.append({**prompts[uid], **finding})
    table(out / COMPLETED, completed)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True, help="Blank blind/assessments.csv")
    parser.add_argument("--compare", type=Path, nargs=2, required=True, metavar=("A", "B"))
    parser.add_argument("--output", type=Path, required=True, help="Private output directory")
    parser.add_argument("--resolutions", type=Path, help="Completed copy of the reconciliation CSV")
    args = parser.parse_args()
    first, second = args.compare
    try:
        stats = compare(args.template, first, second, args.output, args.resolutions)
    except (OSError, ValueError, KeyError, csv.Error, ET.ParseError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Review comparison failed: {exc}\n")
    print(f"Agreement {stats['matches']}/{stats['matched']}. See {args.output / 'agreement.md'}")
    if stats["disagreement_count"] and not args.resolutions:
        print("Pending reconciliation. Complete a copy of reconciliation-template.csv.")
    else:
        print("Wrote", args.output / COMPLETED)


if __name__ == "__main__":
    main()
