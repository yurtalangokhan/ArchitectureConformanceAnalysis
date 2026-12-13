import hashlib
import json
from pathlib import Path

from archdrift.experiments import run_suite
from archdrift.experiments.otlp_capture import relation_present
from archdrift.model.graph import NodeType, RelationType

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "evidence/real/experiments/eshop/ES-M01/runtime"


def test_es_m01_frozen_baseline_and_mutant_are_distinct() -> None:
    nodes = dict.fromkeys(("webapp", "basket-api", "catalog-api"), NodeType.SERVICE)
    for variant in ("baseline", "mutant"):
        path = RUNTIME / f"{variant}.otlp.json"
        record = json.loads((RUNTIME / f"{variant}.execution.json").read_bytes())
        assert record["variant"] == variant
        assert hashlib.sha256(path.read_bytes()).hexdigest() == (
            record["artifacts_sha256"]["traces.otlp.json"]
        )
        assert relation_present(
            trace_file=path, node_types=nodes,
            source="webapp", relation=RelationType.CALLS, target="basket-api",
        )
        assert relation_present(
            trace_file=path, node_types=nodes,
            source="basket-api", relation=RelationType.CALLS, target="catalog-api",
        ) is (variant == "mutant")


def test_es_m01_real_suite_detection() -> None:
    suite = run_suite(project_root=ROOT, suite_file="cases/real/eshop-es-m01-suite.yaml")
    (case,) = suite.cases
    assert case.mutation_id == "ES-M01"
    assert case.result.non_runtime_detected_expected_violation is False
    assert case.result.runtime_detected_expected_violation is True
    assert case.result.fused_detected_expected_violation is True
