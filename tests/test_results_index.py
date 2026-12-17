"""The public tables must resolve to the evidence shipped with the repository."""

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def test_system_indexes_cover_the_catalog_once() -> None:
    subprocess.run([sys.executable, "tools/index_results.py", "--check"], cwd=ROOT, check=True)
    with (RESULTS / "jss/phase5-v1/mutation-catalog.csv").open(encoding="utf-8") as stream:
        catalog = list(csv.DictReader(stream))

    published = []
    for path in sorted(RESULTS.glob("*/mutations.csv")):
        with path.open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                assert path.parent.name == row["system"]
                published.append(row["mutation"])
                for column in ("case", "oracle", "patch", "baseline_trace", "mutant_trace"):
                    assert (ROOT / row[column]).is_file()
                for key in ("icsa_fused", "phase1_paired", "phase3_expanded"):
                    assert bool(row[key]) == (row["cohort"] == "historical")
    assert sorted(published) == sorted(r["mutation"] for r in catalog)
    assert len(published) == len(set(published))
