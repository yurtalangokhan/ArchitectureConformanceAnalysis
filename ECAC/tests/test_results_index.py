"""The public tables must resolve to the evidence shipped with the repository."""

import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def test_system_indexes_cover_the_catalog_once() -> None:
    subprocess.run([sys.executable, "tools/index_results.py", "--check"], cwd=ROOT, check=True)
    with (RESULTS / "study/evaluation-v1/mutation-catalog.csv").open(encoding="utf-8") as stream:
        catalog = list(csv.DictReader(stream))

    published = []
    for path in sorted(RESULTS.glob("*/mutations.csv")):
        with path.open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                assert path.parent.name == row["system"]
                published.append(row["mutation"])
                for column in ("case", "oracle", "patch", "baseline_trace", "mutant_trace"):
                    assert (ROOT / row[column]).is_file()
                for key in ("pooled_fused", "paired_original", "paired_expanded"):
                    assert bool(row[key]) == (row["cohort"] == "historical")
    assert sorted(published) == sorted(r["mutation"] for r in catalog)
    assert len(published) == len(set(published))


def test_integrated_report_tables_match_the_archives() -> None:
    def table(
        release: str, name: str, columns: tuple[str, ...] = (), **filters: str
    ) -> list[list[str]]:
        path = RESULTS / "study" / release / "tables" / f"{name}.csv"
        with path.open(encoding="utf-8", newline="") as stream:
            return [
                [row[k] for k in columns or tuple(row)]
                for row in csv.DictReader(stream)
                if all(row[k] == v for k, v in filters.items())
            ]

    report = (RESULTS / "report.md").read_text(encoding="utf-8")
    tables = [
        [[cell.strip() for cell in line.strip("|").split("|")] for line in block.splitlines()[2:]]
        for block in report.split("\n\n")
        if block.startswith("|")
    ]
    paired, scoped = "evaluation-v1", "completeness-v1"
    assert tables == [
        table(
            paired,
            "views",
            ("View", "Paired", "Rate", "Edit P/R/F1", "Contract P/R/F1"),
            Method="ECAC",
        ),
        table(
            scoped,
            "primary",
            ("Method", "Hits", "P/R/F1", "Coverage", "Cond. acc.", "FS", "FV", "Unknown"),
        ),
        table(scoped, "certificates"),
        table(scoped, "coverage"),
        table(
            paired,
            "retention",
            ("Kept", "Hits", "False SAT", "Unknown", "Edit recall", "Contract recall"),
            View="Full",
            Method="ECAC",
        ),
        table(scoped, "loss"),
    ]
    for link in re.findall(r"\]\(([^)]+)\)", report):
        assert (RESULTS / link.partition("#")[0]).is_file(), link
