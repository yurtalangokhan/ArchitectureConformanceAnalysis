"""Reanalyse the historical cohort from local artifacts only."""

from pathlib import Path

from archdrift.experiments.paired_reporting import run_paired_suite

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    output = root / "results/study/baseline-v1"
    run_paired_suite(root, output)
    print(output / "empirical-validity-report.md")
