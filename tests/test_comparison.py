import csv
from pathlib import Path

import pytest

from iedc.comparison import agreement, compare, distinct, index, match, report
from iedc.models import Row


def pair(a: str, b: str, query: str = "q") -> Row:
    return {
        "assessment_id": "a",
        "query_id": query,
        "study_query_id": "id" + query,
        "subject_system": "demo",
        "role": "baseline",
        "status": "COMPLETE",
        "iedc": a,
        "with": a,
        "without": b,
    }


def test_disagreements_and_denominators() -> None:
    rows = [
        pair("UNKNOWN", "UNKNOWN"),
        pair("SATISFIED", "UNKNOWN"),
        pair("UNKNOWN", "VIOLATED"),
        pair("VIOLATED", "SATISFIED"),
        pair("SATISFIED", "SATISFIED"),
    ]
    result = agreement(rows, "without", "iedc", False)
    assert result["exact"] == 2 and result["exact_rate"] == 0.4
    assert result["jointly_definitive"] == 2 and result["joint_rate"] == 0.5
    assert result["definitive_disagreements"] == result["both_unknown"] == 1
    assert result["only_iedc"] == result["only_without"] == 1
    assert result["descriptive_kappa"] is None
    assert agreement([], "with", "iedc", True)["joint_rate"] is None
    assert agreement(rows[:1], "with", "iedc", True)["descriptive_kappa"] is None
    assert agreement(rows, "with", "iedc", True)["descriptive_kappa"] == 1


def test_no_silent_deduplication() -> None:
    r = pair("SATISFIED", "UNKNOWN")
    assert distinct([r, r]) == ([r], [])
    for other in (
        dict(r, study_query_id="other"),
        dict(r, query_id="other"),
        dict(r, iedc="UNKNOWN"),
    ):
        unique, errors = distinct([r, other])
        assert not unique and errors


def test_only_bounded_eligible_rows() -> None:
    table = (
        b"mutation,role,contract,view,intent,eligible,method,scope,system,type,verdict\n"
        b"m,baseline,c,Bounded,DECLARED,True,ECAC,s,d,t,UNKNOWN\n"
        b"m,baseline,c,Bounded,STRUCTURAL,True,ECAC,s,d,t,VIOLATED\n"
        b"m,baseline,c,Bounded,DECLARED,False,ECAC,s,d,t,VIOLATED\n"
        b"m,baseline,c,Other,DECLARED,True,ECAC,s,d,t,VIOLATED\n"
    )
    assert [r["verdict"] for r in index(table)["m/baseline/c"]] == ["UNKNOWN"]


def test_missing_duplicate_and_mismatched_inputs(tmp_path: Path) -> None:
    q: Row = {
        "assessment_id": "r",
        "subject_system": "d",
        "acquisition_path": "p",
        "contract_type": "t",
    }
    data = {"assessments": [q], "profiles": {"d": {}}}
    link = {"acquisition": "p", "scope": "declarations-v1-x"}
    record = {"method": "ECAC", "system": "d", "type": "t", "scope": "declarations-v1-y"}
    for decisions in (
        [],
        [record, record],
        [record, dict(record, method="ECAC with certificates")],
    ):
        pairs, errors = match(
            data, [q], tmp_path, {}, {"r": decisions, "extra": [record]}, {"r": [link]}
        )
        assert not pairs and len(errors) == 2
        assert {e["assessment_id"] for e in errors} == {"r", "extra"}


def test_frozen_gate_before_comparison(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="independent-results"):
        compare(tmp_path / "m", tmp_path, tmp_path, tmp_path / "unavailable", [])


def test_matrix_and_disagreement_log(tmp_path: Path) -> None:
    rows = [pair("VIOLATED", "UNKNOWN"), pair("SATISFIED", "VIOLATED", "q2")]
    report(tmp_path, rows, rows, [], {})
    with (tmp_path / "agreement-matrix.csv").open() as stream:
        matrix = [
            r
            for r in csv.DictReader(stream)
            if r["group"] == "all" and r["method_a"] == "without" and r["method_b"] == "iedc"
        ]
    assert len(matrix) == 9 and sum(int(r["count"]) for r in matrix) == 2
    with (tmp_path / "disagreements.csv").open() as stream:
        assert {r["without_difference"] for r in csv.DictReader(stream)} == {
            "IEDC_ONLY",
            "DEFINITIVE_DISAGREEMENT",
        }
