"""Synthetic paired declaration reviews. No private submissions are test fixtures."""

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

import pytest

from archdrift.experiments.evaluation_replay import table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from completeness_evaluation import read
from declaration_agreement import COMPLETED, UNRESOLVED, compare
from supplementary_validation import HUMAN, SAT, VIOL, submitted

sys.path.pop(0)


def reviews(root: Path, pairs: list[tuple[str, str]]) -> tuple[Path, Path, Path]:
    template, a, b = (root / name for name in ("blank.csv", "a.csv", "b.csv"))
    prompts = [
        dict(
            validation_id=f"q{i}",
            system="test",
            revision="pin",
            contract='{"id":"test","type":"relation"}',
            artifact="test.yml",
            sha256="fixture",
            location=f"L{i}",
            decision="",
            rationale="",
            source="",
        )
        for i in range(len(pairs))
    ]
    table(template, prompts)
    for j, path in enumerate((a, b)):
        rows = [
            dict(r, decision=pairs[i][j], rationale=f"private, {j} at L{i}", source=HUMAN[1])
            for i, r in enumerate(prompts)
        ]
        table(path, reversed(rows) if j else rows)
    return template, a, b


def test_splits_require_resolutions_and_never_change_initial_metrics(tmp_path: Path) -> None:
    pairs = [(SAT, SAT), (VIOL, SAT), (UNRESOLVED, UNRESOLVED), (VIOL, VIOL), (SAT, UNRESOLVED)]
    files = reviews(tmp_path, pairs)
    before, after = tmp_path / "first", tmp_path / "resolved"
    stats = compare(*files, before)
    assert stats["matched"] == 5 and stats["matches"] == 3
    assert stats["raw_agreement"] == 3 / 5 and stats["expected_agreement"] == 8 / 25
    assert stats["kappa"] == pytest.approx(7 / 17)
    assert stats["reviewer_a"] == {SAT: 2, VIOL: 2, UNRESOLVED: 1}
    assert stats["reviewer_b"] == {SAT: 2, VIOL: 1, UNRESOLVED: 2}
    assert stats["confusion_matrix"][VIOL][SAT] == 1
    assert stats["confusion_matrix"][SAT][VIOL] == 0
    assert stats["disagreement_count"] == stats["unresolved_count"] == 2
    assert stats["both_unresolved"] == 1
    assert not (before / COMPLETED).exists()
    assert [r["validation_id"] for r in read(before / "disagreements.csv")] == ["q1", "q4"]
    form = before / "reconciliation-template.csv"
    rows = read(form)
    assert all(not (r["decision"] or r["rationale"] or r["source"]) for r in rows)
    decisions = [dict(r, decision=VIOL, rationale="resolved", source=HUMAN[0]) for r in rows]
    partial = tmp_path / "partial.csv"
    table(partial, decisions[:1])
    changed = tmp_path / "changed.csv"
    table(changed, [dict(decisions[0], decision_a=SAT), decisions[1]])
    for invalid in (form, partial, changed):
        with pytest.raises(ValueError):
            compare(*files, after, invalid)
        assert not after.exists()
    final = tmp_path / "resolved.csv"
    table(final, reversed(decisions))
    assert compare(*files, after, final) == stats
    for name in ("agreement.json", "agreement.md", "confusion-matrix.csv"):
        assert (before / name).read_bytes() == (after / name).read_bytes()
        assert b"private" not in (after / name).read_bytes()
    imported = submitted(after / COMPLETED, {f"q{i}" for i in range(5)})
    assert imported["q2"]["decision"] == UNRESOLVED
    assert imported["q1"]["decision"] == VIOL and imported["q1"]["source"] == HUMAN[0]
    assert imported["q4"]["rationale"] == "resolved"
    assert imported["q0"]["rationale"] == "[A] private, 0 at L0 | [B] private, 1 at L0"


def test_unanimous_single_category_and_excel_wrapped_csv(tmp_path: Path) -> None:
    template, a, b = reviews(tmp_path, [(SAT, SAT)] * 3)
    # A workbook with one complete CSV record in each shared-string cell.
    lines = a.read_text(encoding="utf-8").splitlines()
    book = tmp_path / "review.csv"
    strings = "".join(f"<si><t>{escape(line)}</t></si>" for line in reversed(lines))
    cells = "".join(
        f'<row><c r="A{i}" t="s"><v>{len(lines) - i}</v></c></row>'
        for i in range(1, len(lines) + 1)
    )
    with ZipFile(book, "x") as z:
        z.writestr("xl/workbook.xml", "<workbook><sheets><sheet/></sheets></workbook>")
        z.writestr("xl/sharedStrings.xml", f"<sst>{strings}</sst>")
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f"<sheetDataRoot><sheetData>{cells}</sheetData></sheetDataRoot>",
        )
    out = tmp_path / "out"
    original = book.read_bytes(), b.read_bytes()
    stats = compare(template, book, b, out)
    assert stats == json.loads((out / "agreement.json").read_bytes())
    assert stats["raw_agreement"] == stats["expected_agreement"] == 1
    assert stats["kappa"] is None
    assert "undefined" in (out / "agreement.md").read_text(encoding="utf-8")
    assert stats["disagreement_count"] == stats["unresolved_count"] == 0
    assert len(read(out / "confusion-matrix.csv")) == 3
    assert all(
        r["decision"] == SAT for r in submitted(out / COMPLETED, {"q0", "q1", "q2"}).values()
    )
    for name in ("disagreements.csv", "reconciliation-template.csv"):
        assert (out / name).read_bytes().startswith(b"validation_id,") and not read(out / name)
    with pytest.raises(ValueError, match="already exists"):
        compare(template, book, b, out)
    assert original == (book.read_bytes(), b.read_bytes())


def test_reject_unpaired_or_modified_reviews(tmp_path: Path) -> None:
    template, a, b = reviews(tmp_path, [(SAT, SAT), (VIOL, VIOL)])
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="distinct"):
        compare(template, a, a, out)
    first, last = read(a)
    for i, rows in enumerate(
        (
            [first],
            [first, first],
            [first, dict(last, validation_id="new")],
            [first, dict(last, source=HUMAN[0])],
            [first, dict(last, sha256="other")],
            [first, dict(last, decision="")],
            [first, dict(last, rationale=" ")],
        )
    ):
        invalid = tmp_path / f"bad-{i}.csv"
        table(invalid, rows)
        with pytest.raises(ValueError):
            compare(template, invalid, b, out)
        assert not out.exists()
