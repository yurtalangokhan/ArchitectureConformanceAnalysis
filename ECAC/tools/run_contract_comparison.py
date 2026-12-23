"""Compare ECAC and Naive Union on the frozen historical inputs."""

from pathlib import Path

from archdrift.experiments.ecac import run_comparison

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    output = root / "results/study/contracts-v1"
    run_comparison(root, output)
    print(output / "comparison.md")
