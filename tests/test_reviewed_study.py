"""Offline checks of review normalization and the released post-hoc analyses."""

import csv
import io
import sys
from pathlib import Path

import pytest

from archdrift.experiments.evaluation import EXPANDED, FULL
from archdrift.experiments.evaluation_replay import table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from completeness_evaluation import ECAC, NAIVE, read
from review_inputs import ADJ, consensus, locate, normalize
from reviewed_study import RELEASE, SCORES, check_reviews, load, rescore
from supplementary_analysis import ARCHIVE
from supplementary_validation import E, H, by_id

sys.path.pop(0)


def test_excel_outer_quotes_preserve_each_value(tmp_path: Path) -> None:
    src, dest = tmp_path / "review.csv", tmp_path / ADJ
    values = ["q1", "UNRESOLVED", '  Açıklama, "evidence"\nsecond line  ']
    line = io.StringIO(newline="")
    csv.writer(line, lineterminator="\n").writerow(values)
    with src.open("x", encoding="utf-8-sig", newline="") as f:
        f.write("id,decision,reason\r\n")
        csv.writer(f).writerow([line.getvalue()[:-1]])
    original = src.read_bytes()
    normalize(src, dest)
    assert locate(tmp_path, "adjudication-completed.csv", ADJ) == dest
    assert src.read_bytes() == original
    assert read(dest) == [dict(zip(("id", "decision", "reason"), values, strict=True))]
    with pytest.raises(FileExistsError):
        normalize(src, dest)
    malformed = tmp_path / "bad.csv"
    malformed.write_text('id,decision,reason\n"q1,revise"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed"):
        normalize(malformed, tmp_path / "other.csv")


def test_consensus_keeps_target_identity_and_private_reasons(tmp_path: Path) -> None:
    actions = read(RELEASE / "validation/consensus.csv")
    tasks = by_id(ARCHIVE / "validation/adjudication-preparation.csv")
    rows = [
        dict(
            tasks[r["mutation"]],
            final_decision=r["final_decision"],
            target_expectation=r["target_expectation"],
            adjudication_reason="synthetic reason",
        )
        for r in actions
    ]
    table(tmp_path / ADJ, reversed(rows))
    assert consensus(tmp_path / ADJ) == actions
    for i, change in enumerate(
        (
            dict(targets="another"),
            dict(final_decision="accept"),
            dict(target_expectation="unchanged"),
            dict(adjudication_reason=" "),
            dict(mutation=rows[1]["mutation"]),
        )
    ):
        path = tmp_path / f"{i}.csv"
        table(path, [dict(rows[0], **change), *rows[1:]])
        with pytest.raises(ValueError):
            consensus(path)


def test_public_review_counts_and_restricted_scores(tmp_path: Path) -> None:
    actions = read(RELEASE / "validation/consensus.csv")
    summary = load(RELEASE / "summary.json")
    stats = load(RELEASE / "validation/agreement.json")
    check_reviews(summary, actions, stats)
    with pytest.raises(ValueError, match="agreement"):
        check_reviews(summary, actions, dict(stats, kappa=1.0))
    rescore(tmp_path, actions, summary)
    for filename in (SCORES, "primary.csv", "accepted-designs.csv", "differences.csv"):
        assert (tmp_path / filename).read_bytes() == (
            RELEASE / "sensitivity" / filename
        ).read_bytes()
    for row in read(tmp_path / SCORES):
        if row["scenario"] == "E_adjudication_v1":
            assert row["excluded_ids"] == "AS-M02/AS-C002|AS-M04/AS-C004"
            assert (row["total"], row["expected_violations"]) == ("171", "28")
    a, b = (by_id(H / f"reviewer-{key}.csv") for key in "ab")
    accepted = {m for m in a if a[m]["reviewer_decision"] == b[m]["reviewer_decision"] == "accept"}
    assert len(accepted) == 23
    frozen = [
        r
        for r in read(E / "ablations.csv")
        if r["mutation"] in accepted and r["view"] == FULL and r["profile"] == EXPANDED
    ]
    for row in read(tmp_path / "accepted-designs.csv"):
        group = [
            r
            for r in frozen
            if r["method"] == (NAIVE if row["method"] == NAIVE else ECAC)
            and row["system"] in ("all", r["system"])
        ]
        assert int(row["mutations"]) == len(group)
        assert int(row["detected"]) == sum(r["detected"] == "True" for r in group)
        for key in (
            "total",
            "expected_violations",
            "definitive",
            "true_positive",
            "false_positive",
        ):
            assert int(row[key]) == sum(int(r[key]) for r in group)
