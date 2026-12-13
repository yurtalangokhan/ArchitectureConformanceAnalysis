import json
from collections import Counter
from pathlib import Path

import yaml

from archdrift.experiments import run_suite, write_suite_reports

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

    stored = json.loads((REPORTS / "suite-result.json").read_bytes())
    # The current checkout can advance after the reports are committed.
    replay = result.model_copy(update={"git_commit": stored["git_commit"]})
    reports = write_suite_reports(result=replay, output_dir=tmp_path)
    for path in (
        reports.result_json, reports.manifest_json, reports.summary_csv, reports.report_markdown,
    ):
        assert path.read_text(encoding="utf-8") == (REPORTS / path.name).read_text(encoding="utf-8")
