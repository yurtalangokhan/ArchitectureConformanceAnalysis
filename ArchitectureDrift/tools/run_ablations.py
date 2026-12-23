"""Replay the paired evidence ablations without running any subject."""

import argparse
from pathlib import Path

from archdrift.experiments.ablation_reporting import run_ablations
from archdrift.experiments.corpus import validate_corpus

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-checkouts",
        action="store_true",
        help="Also check the local pins, source anchors and patch applicability.",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.verify_checkouts:
        validate_corpus(root)
    output = root / "results/study/ablation-v1"
    run_ablations(root, output)
    print(output / "ablations.md")
