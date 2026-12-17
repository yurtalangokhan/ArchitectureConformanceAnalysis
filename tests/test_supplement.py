"""The TeaStore addendum must preserve the 32-case release and evidence roles."""

import csv
import json
import shutil
from collections import Counter
from pathlib import Path

import pytest

from archdrift.analysis.ecac import Intent, Policy, Verdict, assess_document
from archdrift.analysis.paired import attribute_changes
from archdrift.experiments.acquisition import (
    DESIGN,
    REPORT,
    SUPPLEMENT_REPORT,
    TRACE,
    check_pair,
    sha,
    spans,
    verify_execution,
)
from archdrift.experiments.corpus import (
    SUPPLEMENT,
    SUPPLEMENT_LOCK,
    require_fresh_case,
    supplement_hashes,
    validate_supplement,
)
from archdrift.experiments.runner import load_case_definition, reconstruct_evidence
from archdrift.experiments.suite import load_suite_definition
from archdrift.model.mutation_implementation import load_corpus_manifest

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / SUPPLEMENT_REPORT


def test_only_one_supplemental_declaration() -> None:
    original = load_corpus_manifest(ROOT, include_supplement=False).implementations
    current = load_corpus_manifest(ROOT).implementations
    assert current[:-1] == original and len(original) == 32
    assert current[-1].mutation_id == "TS-M11"
    assert json.loads((ROOT / SUPPLEMENT_LOCK).read_bytes()) == supplement_hashes(ROOT)
    truth = validate_supplement(ROOT)
    assert truth.mutation_delta.added_relation_identities == {("image", "CALLS", "auth")}
    assert not truth.mutation_delta.removed_relation_identities
    assert truth.mutant_conformance.violated_contract_ids == {"TS-C011"}
    with pytest.raises(ValueError, match="Only new"):
        require_fresh_case(ROOT, "eshop", "TS-M11")


@pytest.mark.integration
def test_extended_suite_preserves_every_original_input() -> None:
    old = load_suite_definition(ROOT / DESIGN / "master-suite.yaml")
    new = load_suite_definition(ROOT / SUPPLEMENT / "master-suite.yaml")
    assert new.cases == (*old.cases, "cases/study/acquisition-v2/teastore/TS-M11.yaml")
    manifest = json.loads((OUTPUT / "suite-manifest.json").read_bytes())
    assert manifest[:-1] == json.loads((ROOT / REPORT / "suite-manifest.json").read_bytes())
    assert [entry["case_file"] for entry in manifest] == list(new.cases)
    with (OUTPUT / "inventory.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert tuple(r["case"] for r in rows) == new.cases
    assert len({r["mutation"] for r in rows}) == len(rows) == 33
    assert Counter(r["system"] for r in rows) == {"astronomy-shop": 11, "eshop": 11, "teastore": 11}
    assert Counter(r["status"] for r in rows) == {"historical": 16, "verified fresh": 17}
    for path, digest in json.loads((OUTPUT / "hashes.json").read_bytes()).items():
        assert sha(ROOT / path) == digest
    with pytest.raises(ValueError, match="frozen"):
        require_fresh_case(ROOT, "teastore", "TS-M11")


@pytest.mark.integration
def test_binding_is_verified_independently_of_detection(tmp_path: Path) -> None:
    entries = json.loads((OUTPUT / "attempts.json").read_bytes())
    base, mutant = [row for row in entries if row["outcome"]["valid"]]
    for row in (base, mutant):
        record = verify_execution(ROOT, ROOT / row["path"], row["start"], row["outcome"]["hashes"])
        assert record == row["record"]
    assert not spans(ROOT / base["path"] / TRACE) & spans(ROOT / mutant["path"] / TRACE)
    check_pair(mutant["start"], base["start"], mutant["record"], base["record"])
    with pytest.raises(ValueError, match="image environment"):
        check_pair(
            mutant["start"],
            base["start"],
            {**mutant["record"], "other_bindings_sha256": "changed"},
            base["record"],
        )
    shutil.copyfile(ROOT / mutant["path"] / TRACE, tmp_path / TRACE)
    execution = tmp_path / "execution.json"
    execution.write_text(json.dumps({**mutant["record"], "auth_addr": []}), encoding="utf-8")
    hashes = {**mutant["outcome"]["hashes"], "execution.json": sha(execution)}
    with pytest.raises(ValueError, match="deployment"):
        verify_execution(ROOT, tmp_path, mutant["start"], hashes)


@pytest.mark.integration
def test_paired_declaration_and_separate_runtime_verdict() -> None:
    case = load_case_definition(ROOT / SUPPLEMENT / "teastore/TS-M11.yaml")
    before = reconstruct_evidence(ROOT, case, role="baseline")
    after = reconstruct_evidence(ROOT, case, role="mutant")
    contracts = validate_supplement(ROOT).contracts
    report = json.loads((OUTPUT / "observations.json").read_bytes())[case.variant]
    change = attribute_changes(
        before.non_runtime, after.non_runtime, contracts, matched_descriptors=True
    )
    assert change.model_dump(mode="json") == report["paired"]["non_runtime"]
    assert change.confirmed_new_declarations == ("TS-C011",)
    assert not change.pre_existing
    assert report["DECLARED"]["only_in_mutant"] == ["image CALLS auth"]
    assert report["POTENTIAL"] == {"only_in_baseline": [], "only_in_mutant": []}
    for role, views in (("baseline", before), ("mutant", after)):
        for intent in Intent:
            (decision,) = assess_document(
                views.fused, contracts, policy=Policy(intent=intent, scope_id=f"TS-M11/{role}")
            )
            assert decision.model_dump(mode="json") == report["ecac"][role][intent.value]
            if intent == Intent.OBSERVED and not decision.support:
                assert decision.verdict == Verdict.UNKNOWN
