"""Regression tests for the offline supplement. All mock submissions stay in tmp_path."""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

from archdrift.experiments.evaluation import FULL, Row
from archdrift.experiments.evaluation_replay import table
from tests.test_ecac import EDGE, FORBID, assess, closed, view

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from completeness_evaluation import CLOSED, ECAC, NAIVE, WITNESS, read
from run_evaluation import hashes
from supplementary_analysis import build, inputs, verify
from supplementary_artifacts import check_patch, compose_slot, project_slot
from supplementary_comparison import direct_policy, discrepancy, match, score
from supplementary_validation import (
    AUTHOR,
    AUTO,
    HUMAN,
    SAT,
    UNK,
    VIOL,
    C,
    E,
    H,
    by_id,
    index,
    submitted,
)

sys.path.pop(0)


@pytest.fixture(scope="module")
def release(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("offline")
    build(folder, inputs(None, None))
    return folder


def test_initial_pairs_and_pending_actions(release: Path) -> None:
    folder = release / "validation"
    a, b = (by_id(H / f"reviewer-{name}.csv") for name in "ab")
    summary = json.loads((folder / "expert-review-summary.json").read_bytes())
    tasks = by_id(folder / "adjudication-preparation.csv")
    assert a.keys() == b.keys() == by_id(E / "mutation-catalog.csv").keys()
    assert summary["matches"] == sum(
        a[m]["reviewer_decision"] == b[m]["reviewer_decision"] for m in a
    )
    assert summary["jointly_accepted"] == len(a) - len(tasks)
    assert summary["final_accepted"] is None
    assert set(tasks) == set(summary["pending"]) and all(
        not r["final_decision"] for r in tasks.values()
    )
    with pytest.raises(ValueError, match="adjudication"):
        submitted(folder / "adjudication-preparation.csv", set(tasks), designs=True)


def test_reject_missing_duplicate_unknown_or_invalid_reviews(tmp_path: Path) -> None:
    path = tmp_path / "mock.csv"
    row = dict(validation_id="fixture", source=HUMAN[0], decision=SAT, rationale="mock")
    table(path, [row])
    assert submitted(path, {"fixture"})["fixture"] == row
    with pytest.raises(ValueError, match="unknown"):
        submitted(path, {"other"})
    for i, invalid in enumerate(
        (
            [row, row],
            [dict(row, source=AUTO)],
            [dict(row, rationale=" ")],
            [dict(row, decision=UNK)],
        )
    ):
        path = tmp_path / f"invalid-{i}.csv"
        table(path, invalid)
        with pytest.raises(ValueError):
            submitted(path, {"fixture"})


def test_context_projection_and_reused_observations(release: Path) -> None:
    folder = release / "validation"
    mapping = read(folder / "declaration-context-mapping.csv")
    contexts = by_id(folder / "declaration-contexts.csv", "validation_id")
    eligible = [r for r in read(C / "scope-eligibility.csv") if r["eligible"] == "True"]
    fields = ("mutation", "role", "contract")
    assert index(mapping, *fields).keys() == index(eligible, *fields).keys()
    assert {r["validation_id"] for r in mapping} == contexts.keys()
    assert (
        len(contexts)
        == len(
            index(
                list(contexts.values()),
                "system",
                "revision",
                "sha256",
                "configuration",
                "intent",
                "query",
            )
        )
        < len(mapping)
    )
    ids = index(mapping, *fields)
    assert (
        ids["AS-M10", "mutant", "AS-C008"]["validation_id"]
        == ids["AS-M07", "baseline", "AS-C008"]["validation_id"]
    )
    assert (
        ids["AS-M07", "mutant", "AS-C008"]["validation_id"]
        != ids["AS-M07", "baseline", "AS-C008"]["validation_id"]
    )
    findings = read(folder / "declaration-validation.csv")
    assert (
        index(findings, *fields).keys()
        == index([r for r in mapping if r["changed"] == "True"], *fields).keys()
    )
    assert {r["validation_source"] for r in findings} == {AUTHOR, AUTO}
    assert all(r["expected"] == contexts[r["validation_id"]]["artifact_finding"] for r in findings)


def test_blind_packet_and_protected_imports(tmp_path: Path, release: Path) -> None:
    workspace = tmp_path / "private"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    build(scratch, {}, packet=workspace)
    blind = workspace / "blind"
    rows = read(blind / "assessments.csv")
    links = read(workspace / "private-mapping.csv")
    assert {r["validation_id"] for r in links} == index_ids(rows)
    assert len(rows) < len(links)
    assert all((blind / r["artifact"]).exists() and not r["decision"] for r in rows)
    assert all(
        not {"before", "after", "expected", "artifact_finding", "label", "correct"} & r.keys()
        for r in rows
    )
    assert "ECAC" not in (blind / "README.md").read_text(encoding="utf8")
    assert not list(blind.rglob("*mapping*"))
    # Synthetic records exercise import, disagreement, unresolved status and versioned scoring.
    mock = tmp_path / "mock.csv"
    table(
        mock,
        [
            dict(
                r, decision="UNRESOLVED" if i else VIOL, rationale="private sample", source=HUMAN[0]
            )
            for i, r in enumerate(rows)
        ],
    )
    actions = tmp_path / "mock-actions.csv"
    table(
        actions,
        [
            dict(
                r,
                final_decision="revise",
                adjudication_reason="private sample",
                target_expectation="UNRESOLVED" if i == 0 else "unchanged",
            )
            for i, r in enumerate(read(workspace / "adjudication.csv"))
        ],
    )
    protected = mock.read_bytes(), actions.read_bytes()
    output = tmp_path / "derived"
    output.mkdir()
    build(output, inputs(actions, mock), actions, mock)
    assert protected == (mock.read_bytes(), actions.read_bytes())
    assert all(b"private sample" not in p.read_bytes() for p in output.rglob("*") if p.is_file())
    findings = read(output / "validation/declaration-validation.csv")
    assert any(r["status"] == "unresolved" and not r["expected"] for r in findings)
    assert any(
        r["validation_source"] == HUMAN[0] and r["status"] == "inconsistent" for r in findings
    )
    original = json.loads((release / "summary.json").read_bytes())["scores"]
    derived = json.loads((output / "summary.json").read_bytes())["scores"]
    assert derived["A_reference/ECAC"] == original["A_reference/ECAC"]
    assert derived["E_adjudication_v1/ECAC"]["total"] < original["A_reference/ECAC"]["total"]


def index_ids(rows: list[Row]) -> set[str]:
    return {k[0] for k in index(rows, "validation_id")}


def test_direct_inspection_rejects_ambiguous_syntax() -> None:
    text = 'services:\n  a:\n    environment:\n      B_ADDR: "b:80"\n  b:\n'
    assert compose_slot(text, "a", "b", "CALLS", "", {})[0]
    for bad in (text.replace("b:80", "c:80"), text.replace("  b:", '      B_ADDR: "b:80"\n  b:')):
        with pytest.raises(ValueError):
            compose_slot(bad, "a", "b", "CALLS", "", {})
    project = (
        'var b = builder.AddProject<Projects.B>("b");\n'
        'var a = builder.AddProject<Projects.A>("a")\n    .WithReference(b);'
    )
    assert project_slot(project, "a", "b")[0]
    with pytest.raises(ValueError):
        project_slot("if (flag)\n" + project, "a", "b")
    with pytest.raises(ValueError):
        check_patch("before", "after", "", "fixture")


def test_shared_omission_can_evade_conflict_detection() -> None:
    # A synthetic artifact contains an explicit slot. Both external procedures omit it.
    text = 'services:\n  a:\n    environment:\n      B_ADDR: "b:80"\n  b:\n'
    assert compose_slot(text, "a", "b", "CALLS", "", {})[0]
    missing = view(nodes=("a", "b"))
    assert assess(missing, FORBID, closed()).verdict == SAT
    assert assess(view(EDGE), FORBID, closed()).reason == "CONFLICT"
    cert = closed()
    other = cert.model_copy(update={"graph": cert.graph.model_copy(update={"revision": "other"})})
    assert assess(missing, FORBID, other).verdict == UNK


def test_strict_method_join_and_label_handling() -> None:
    unit = dict(
        mutation="m",
        role="mutant",
        contract="c",
        view=FULL,
        system="s",
        intent="STRUCTURAL",
        type="REQUIRED_RELATION",
        scope="scope",
        verdict=SAT,
        method=ECAC,
    )
    other = dict(unit, method=NAIVE)
    assert len(match([unit, other], (NAIVE, ECAC))) == 1
    for invalid in ([unit], [unit, other, other], [unit, dict(other, scope="another")]):
        with pytest.raises(ValueError):
            match(invalid, (NAIVE, ECAC))
    with pytest.raises(ValueError, match="label"):
        score([dict(unit, label="")])
    assert "contract_precision" not in score([dict(unit, label=VIOL)], positive_only=True)


def test_common_baseline_exclusions_and_failure_partition(release: Path) -> None:
    rows = read(release / "sensitivity/reference-label-sensitivity.csv")
    common = [r for r in rows if r["scenario"] == "C_baseline_aware"]
    assert {r["method"] for r in common} == {NAIVE, WITNESS, ECAC}
    assert len({r["excluded_ids"] for r in common}) == 1
    documented = read(E.parent / "baseline-v1/baseline-violations.csv")
    assert set(common[0]["excluded_ids"].split("|")) == {
        r["mutation"] + "/" + r["contract"] for r in documented if r["mode"] == "FUSED"
    }
    diagnoses = by_id(release / "diagnostics/mutation-diagnostics.csv")
    missed = {
        r["mutation"]
        for r in read(E / "per-mutation.csv")
        if r["method"] == ECAC and r["detected"] == "False"
    }
    groups = read(release / "diagnostics/failure-taxonomy.csv")
    assert Counter(m for r in groups for m in r["mutations"].split("|")) == Counter(missed)
    assert all(diagnoses[m]["primary"] != "DETECTED" for m in missed)


def test_matrices_and_populations(release: Path) -> None:
    cells = read(release / "decisions/decision-transition-matrices.csv")
    archived = read(C / "intent-aware-decisions.csv")
    for view_name, left, right in [(FULL, NAIVE, ECAC), ("Bounded", ECAC, CLOSED)]:
        matrix = [
            r
            for r in cells
            if r["view"] == view_name
            and r["role"] == "mutant"
            and r["left"] == left
            and r["right"] == right
        ]
        assert len(index(matrix, "before", "after")) == 9
        for method, side in ((left, "before"), (right, "after")):
            expected = Counter(
                r["verdict"]
                for r in archived
                if r["role"] == "mutant"
                and r["view"] == view_name
                and r["method"] == method
                and (view_name == "Bounded" or r["intent"] == "STRUCTURAL")
            )
            assert all(
                sum(int(r["count"]) for r in matrix if r[side] == k) == n
                for k, n in expected.items()
            )
    stats = read(release / "sensitivity/statistical-sensitivity.csv")
    for r in stats:
        if r["unit"] == "mutation":
            assert (
                sum(int(r[k]) for k in ("both", "left_only", "right_only", "neither"))
                == int(r["matched"])
                == len(by_id(E / "mutation-catalog.csv"))
            )
        else:
            assert not r["risk_difference"] and not r["exact_system_flip_p"]


def test_explicit_policy_and_partial_mapping() -> None:
    nodes = {"a", "b", "c"}
    ref = {"a CALLS b", "b CALLS c"}
    result = discrepancy(ref, {"a CALLS b", "a CALLS c", "a CALLS outside"}, nodes)
    assert result == dict(
        convergence={"a CALLS b"},
        divergence={"a CALLS c"},
        absence={"b CALLS c"},
        unmapped={"a CALLS outside"},
    )
    q = dict(type="REQUIRED_RELATION", source="a", relation="CALLS", target="b")
    assert direct_policy(q, ref, nodes)[0] == "a CALLS b"
    assert (
        direct_policy(dict(q, type="FORBIDDEN_RELATION", target="c"), ref, nodes)[0] == "a CALLS c"
    )
    for invalid in (dict(q, type="MEDIATION"), dict(q, target="outside"), dict(q, target="c")):
        assert not direct_policy(invalid, ref, nodes)[0]


def test_verify_is_read_only_and_detects_drift(tmp_path: Path) -> None:
    source = inputs(None, None)
    build(tmp_path, source)
    original = hashes(tmp_path)
    manifest = tmp_path / "manifest.json"
    assert original == json.loads(manifest.read_bytes())["artifacts_sha256"]
    assert "manifest.json" not in original
    verify(tmp_path, source)
    assert hashes(tmp_path) == original
    with pytest.raises(ValueError, match="changed-input"):
        verify(tmp_path, dict(source, raw_sha256={"changed-input": "test"}))
    manifest.write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="manifest"):
        verify(tmp_path, source)
    assert manifest.read_text(encoding="utf8") == "{}"
