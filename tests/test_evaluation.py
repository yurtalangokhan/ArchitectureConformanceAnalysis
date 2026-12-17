"""Offline invariants for the paired release and its denominators."""

import csv
import json
from collections import Counter
from pathlib import Path

import pytest
import yaml

from archdrift.adapters.otel import OtelAdapter
from archdrift.analysis.ecac import FAMILY, Intent
from archdrift.analysis.normalize import canonicalize_observation
from archdrift.experiments.acquisition import sha
from archdrift.experiments.ecac import METHODS
from archdrift.experiments.evaluation import (
    DESIGN,
    EXPANDED,
    FULL,
    REPORT,
    Capture,
    Row,
    fingerprint,
    inputs,
    roster,
)
from archdrift.experiments.evaluation_metrics import paired, prf, summarize
from archdrift.experiments.recorded_paths import published_path, recorded_id

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / REPORT


def rows(name: str, **keys: str) -> list[dict[str, str]]:
    with (OUT / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return [r for r in csv.DictReader(stream) if all(r[k] == v for k, v in keys.items())]


@pytest.mark.parametrize("mid", ["AS-M01", "TS-M11"])
def test_whole_trace_projection_matches_filtered_otlp(mid: str, tmp_path: Path) -> None:
    pair = next(p for p in roster(ROOT) if p.mid == mid)
    path = pair.files("mutant")[2]
    capture = Capture.read(ROOT / path)
    _, _, keep = next(capture.masks([50], [1729]))
    assert 0 < len(keep) < len(capture.sizes)
    raw = json.loads((ROOT / path).read_bytes())
    for resource in raw["resourceSpans"]:
        for scope in resource["scopeSpans"]:
            scope["spans"] = [span for span in scope["spans"] if span["traceId"] in keep]
    filtered = tmp_path / "filtered.otlp.json"
    filtered.write_text(json.dumps(raw), encoding="utf-8")
    assert Capture.read(filtered).sizes == {tid: capture.sizes[tid] for tid in keep}
    # A filtered trace still belongs to the original capture, even after relocation.
    identifier = recorded_id(path)
    assert published_path(identifier) == path
    observed = OtelAdapter(
        filtered,
        artifact_id=identifier,
        aliases=pair.case.alias_map,
        node_types=pair.case.node_types,
    ).collect()
    projected = inputs(ROOT, pair, "mutant").retain(keep)
    actual = [c for c in projected.candidates if FAMILY[c.evidence[0].type] == Intent.OBSERVED]
    assert actual and actual == [canonicalize_observation(o) for o in observed]


def test_denominators_and_paired_uncertainty() -> None:
    assert prf("edit", 0, 0, 1) == {"edit_precision": None, "edit_recall": 0, "edit_f1": 0}
    a: list[Row] = [
        dict(
            system=str(i // 2),
            mutation=str(i),
            detected=False,
            unavailable="",
            expected_violations=1,
            expected_satisfactions=1,
            total=2,
            true_positive=0,
            incorrect_satisfactions=0,
            false_positive=0,
            definitive=0,
        )
        for i in range(6)
    ]
    b = [dict(r, detected=True, true_positive=1, definitive=1) for r in a]
    contrast = paired(a, b)
    assert contrast["right_only"] == 6 and contrast["risk_difference"] == 1
    assert contrast["assignments"] == 8 and contrast["exact_system_flip_p"] == 0.25
    assert contrast["decision_coverage_difference_lo"] == 0.5
    with pytest.raises(ValueError, match="Repeated mutation"):
        summarize(a + a)
    with pytest.raises(ValueError, match="Duplicate paired"):
        paired(a, b + b)
    b[0]["unavailable"] = "Source"
    assert paired(a, b)["matched"] == 5
    b[1]["total"] = 3
    with pytest.raises(ValueError, match="Different contract"):
        paired(a, b)


def test_inventory_and_attempt_accounting() -> None:
    pairs = roster(ROOT)
    catalog = rows("mutation-catalog")
    mids = [r["mutation"] for r in catalog]
    assert [p.mid for p in pairs] == mids
    assert len(set(mids)) == len(mids) == 33
    assert Counter(p.case.system_id for p in pairs) == {
        "astronomy-shop": 11,
        "eshop": 11,
        "teastore": 11,
    }
    assert [r["mutation"] for r in rows("ground-truth-review")] == mids
    assert {r["oracle_version"] for r in catalog} == {"1.0"}
    inventory = rows("evidence-inventory")
    assert len({(r["mutation"], r["role"]) for r in inventory}) == len(inventory) == 66
    attempts = rows("acquisition-attempts")
    assert len(attempts) == len({r["attempt"] for r in attempts}) == 42
    assert all(bool(r["exclusion"]) == (r["valid"] == "False") for r in attempts)
    assert Counter(r["run"] for r in attempts if r["valid"] == "True") == {
        "0": 7,
        "1": 17,
        "2": 3,
        "3": 3,
    }
    repeats = rows("workload-runs", view=FULL, method="ECAC")
    assert len(repeats) == 9
    t = [r for r in repeats if r["mutation"] == "TS-M10"]
    assert t[0]["baseline_digest"] == t[1]["baseline_digest"] != t[2]["baseline_digest"]
    assert t[2]["condition"] == "tea-extra"


def test_full_mutant_decisions_and_ablation_cells() -> None:
    results = rows("ablations")
    assert len(results) == (33 + 16) * 7 * len(METHODS)
    missing = [r for r in results if r["unavailable"]]
    assert len(missing) == 5 * 4 * len(METHODS)
    assert all(
        r["profile"] == "original"
        and r["system"] == "teastore"
        and "Source" in r["view"]
        and not r["detected"]
        for r in missing
    )
    for method in METHODS:
        cases = rows("per-mutation", method=method)
        assert len(cases) == len({r["mutation"] for r in cases}) == 33
        assert sum(r["detected"] == "True" for r in cases) == 18
        assert sum(r["confirmed_declaration"] == "True" for r in cases) == 10
        for r in cases:
            assert (r["detected"] == "True") == (
                r["contract_transition"] == "True" and r["structural_fn"] == "0"
            )
        cells = dict(profile=EXPANDED, view=FULL, method=method)
        (m,) = rows("metrics", scope="all", **cells)
        decisions = rows("contract-decisions", **cells)
        assert len(decisions) == int(m["total"]) == 173
        assert sum(r["model_positive"] == "True" for r in decisions) == 35
        assert sum(r["mutant"] != "UNKNOWN" for r in decisions) == int(m["definitive"])
        for key, positive, verdict in [
            ("incorrect_satisfactions", "True", "SATISFIED"),
            ("false_positive", "False", "VIOLATED"),
            ("true_positive", "True", "VIOLATED"),
        ]:
            assert int(m[key]) == sum(
                r["model_positive"] == positive and r["mutant"] == verdict for r in decisions
            )
        assert sum(int(r["total"]) for r in rows("metrics", scope="contract_type", **cells)) == 173
        assert sum(int(r["structural_fn"]) for r in cases) == 16
        assert int(m["structural_fp"]) == 3 < int(m["reference_fp"])
        assert float(m["unknown_rate"]) + float(m["decision_coverage"]) == pytest.approx(1)
        assert all(
            r["detected"] == "False"
            for r in cases
            if r["mutation"] in {"AS-M07", "ES-M06", "TS-M06"}
        )


def test_derived_masks_and_robustness_denominators() -> None:
    plan = yaml.safe_load((ROOT / DESIGN / "protocol.yaml").read_bytes())["retention"]
    files = {r["runtime_sha256"] for r in rows("evidence-inventory")}
    masks = [
        json.loads(line) for line in (OUT / "derived/trace-masks.jsonl").read_bytes().splitlines()
    ]
    assert {m["sha256"] for m in masks} == files
    assert len(masks) == len(files)
    for m in masks:
        ids = m["trace_ids"]
        assert len(set(ids)) == len(ids) == len(m["spans"])
        for seed in plan["seeds"]:
            previous = set(range(len(ids)))
            for rate in plan["percentages"][1:]:
                current = set(m["keep"][f"{seed}/{rate}"])
                assert current <= previous and len(current) == (len(ids) * rate + 50) // 100
                previous = current
    conditions = rows("robustness")
    assert len(conditions) == 4 * 2 * (1 + 5 * 3)
    assert all(r["available"] == "33" and r["total"] == "173" for r in conditions)
    pairs = rows("robustness-pairs")
    assert (
        len({(r["mutation"], r["view"], r["method"], r["seed"], r["retention"]) for r in pairs})
        == len(pairs)
        == len(conditions) * 33
    )
    for r in conditions:
        if r["retention"] == "100":
            assert not r["seed"] and not r["lost_ids"] and not r["gained_ids"]
            (primary,) = rows(
                "metrics", scope="all", profile=EXPANDED, view=r["view"], method=r["method"]
            )
            for k in ("detected", "contract_recall", "incorrect_satisfaction_rate", "unknown_rate"):
                assert r[k] == primary[k]


def test_archived_digests_and_benchmarks() -> None:
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    for path, digest in manifest["artifacts_sha256"].items():
        assert sha(OUT / path) == digest
    for path, digest in json.loads((OUT / "input-hashes.json").read_bytes()).items():
        assert sha(ROOT / path) == digest
    for method in METHODS:
        trials = rows("performance", method=method)
        assert len(trials) == 3
        expected = fingerprint(
            [
                r[f"{role}_signature"]
                for r in rows("per-mutation", method=method)
                for role in ("baseline", "mutant")
            ]
        )
        assert {r["signature"] for r in trials} == {expected}
        assert all(
            int(r["graphs"]) == 66 and float(r["replay_ms"]) > 0 and int(r["peak_rss_bytes"]) > 0
            for r in trials
        )
