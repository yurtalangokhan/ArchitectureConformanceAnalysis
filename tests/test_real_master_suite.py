from collections import Counter
from pathlib import Path

import yaml

from archdrift.experiments import run_suite, write_suite_reports
from archdrift.experiments.suite import replay_frozen_suite

ROOT = Path(__file__).resolve().parents[1]
MASTER = "cases/real/master-suite.yaml"
REPORTS = ROOT / "results/real-experiments/master"


def test_master_suite_reproduces_frozen_reports(tmp_path: Path) -> None:
    result = run_suite(project_root=ROOT, suite_file=MASTER)
    fixture_suite = yaml.safe_load((ROOT / "cases/suite.yaml").read_bytes())

    assert Counter(case.system_id for case in result.cases) == {
        "astronomy-shop": 6,
        "eshop": 5,
        "teastore": 5,
    }
    for case in result.cases:
        assert case.case_file.startswith(f"cases/real/{case.system_id}/")
        assert case.case_file not in fixture_suite["cases"]
        evidence_paths = {
            artifact.path
            for artifact in case.input_manifest.artifacts
            if artifact.path.startswith("evidence/")
        }
        evidence_root = f"evidence/real/experiments/{case.system_id}/{case.mutation_id}/"
        assert evidence_paths == {
            evidence_root + name
            for name in (
                "non-runtime/observations.json",
                "runtime/baseline.otlp.json",
                "runtime/mutant.otlp.json",
                "runtime/baseline.execution.json",
                "runtime/mutant.execution.json",
            )
        }
    assert result.overall.non_runtime.fully_detected_case_count == 6
    assert result.overall.runtime.fully_detected_case_count == 10
    assert result.overall.fused.fully_detected_case_count == 13

    # The current implementation and support records must differ. Check every
    # other result field and replay the four original reports from archived views.
    replay = replay_frozen_suite(project_root=ROOT, result_file=REPORTS / "suite-result.json")
    assert result.overall == replay.overall
    assert result.systems == replay.systems
    for current, historical in zip(result.cases, replay.cases, strict=True):
        assert current.input_manifest == historical.input_manifest
        observed = current.result
        archived = historical.result
        assert observed.model_dump(exclude={"views"}) == archived.model_dump(exclude={"views"})
        assert observed.views.non_runtime == archived.views.non_runtime
        for active, pooled in (
            (observed.views.runtime, archived.views.runtime),
            (observed.views.fused, archived.views.fused),
        ):
            assert active.graph == pooled.graph
            assert all(
                not e.artifact.endswith("baseline.otlp.json")
                for node in active.node_support
                for e in node.evidence
            )
            assert all(
                not e.artifact.endswith("baseline.otlp.json")
                for edge in active.relation_support
                for e in edge.evidence
            )
    reports = write_suite_reports(result=replay, output_dir=tmp_path)
    for path in (
        reports.result_json,
        reports.manifest_json,
        reports.summary_csv,
        reports.report_markdown,
    ):
        assert path.read_text(encoding="utf-8") == (REPORTS / path.name).read_text(encoding="utf-8")
