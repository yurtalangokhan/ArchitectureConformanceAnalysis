"""Verify the original release, then admit one independent TeaStore pair."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import yaml
from freeze_acquisition import (
    PINS,
    ROOT,
    Row,
    collect,
    compare,
    design,
    dump,
    evidence,
    freeze_hashes,
    make_case,
    put,
    read,
    table,
    verify_frozen,
)
from run_teastore_runtime import check_trace

from archdrift.analysis.ecac import Intent, Policy, assess_document
from archdrift.analysis.paired import attribute_changes
from archdrift.experiments.acquisition import (
    DESIGN,
    REPORT,
    SUPPLEMENT_EVIDENCE,
    SUPPLEMENT_REPORT,
    TRACE,
    check_pair,
    sha,
    spans,
    verify_inputs,
)
from archdrift.experiments.corpus import SUPPLEMENT, validate_supplement
from archdrift.experiments.runner import CaseDefinition, load_ground_truth, reconstruct_evidence
from archdrift.experiments.suite import build_case_input_manifest, load_suite_definition
from archdrift.model.mutation_implementation import load_corpus_manifest

MID = "TS-M11"
SYSTEM = "teastore"


def verified_pair(entries: list[Row], previous: list[Row]) -> tuple[Row, Row]:
    valid = [row for row in entries if row["outcome"]["valid"]]
    if [row["start"]["run"] for row in valid] != [0, 1]:
        raise ValueError("Require exactly one baseline and one primary execution")
    base, mutant = valid
    for row in entries:
        path = Path(row["path"])
        if (
            row["start"]["mutation"] != MID
            or read(path / "start.json") != row["start"]
            or read(path / "outcome.json") != row["outcome"]
            or bool(row["exclusion"]) != (not row["outcome"]["valid"])
        ):
            raise ValueError("Inconsistent attempt inventory")
        if not row["outcome"]["valid"]:
            continue
        if read(path / "execution.json") != row["record"]:
            raise ValueError("Changed execution record")
        check_trace(ROOT / path / TRACE)
        if sha(ROOT / path / "collector.yaml") != row["outcome"]["hashes"]["collector.yaml"]:
            raise ValueError("Changed collector")
    check_pair(mutant["start"], base["start"], mutant["record"], base["record"])
    if (
        mutant["start"]["baseline"] != base["source"] + "/raw"
        or base["start"]["baseline"] is not None
        or base["start"]["baseline_sha256"] is not None
        or base["start"]["runner_sha256"] != mutant["start"]["runner_sha256"]
        or base["outcome"]["hashes"]["collector.yaml"]
        != mutant["outcome"]["hashes"]["collector.yaml"]
    ):
        raise ValueError("Incompatible capture settings")
    baseline = read(
        Path("evidence/real/experiments/teastore/TS-M01/runtime/baseline.execution.json")
    )
    if base["record"]["inputs_sha256"] != baseline["inputs_sha256"]:
        raise ValueError("TeaStore binaries, agent, startup script or seed differ from the pin")
    seen: set[tuple[str, str]] = set()
    for row in [*previous, *valid]:
        if row["outcome"]["valid"]:
            ids = spans(ROOT / row["path"] / TRACE)
            if ids & seen:
                raise ValueError("Reused runtime spans")
            seen.update(ids)
    return base, mutant


def analyze(case: CaseDefinition, base: Row, mutant: Row) -> Row:
    baseline = read(
        Path(case.baseline_non_runtime.observation_files[0]).with_name("acquisition.json")
    )
    variant = read(Path(case.non_runtime.observation_files[0]).with_name("acquisition.json"))
    if any(baseline[k] != variant[k] for k in ("commit", "descriptor", "scans")):
        raise ValueError("Incompatible descriptor or source profiles")
    before = reconstruct_evidence(ROOT, case, role="baseline")
    after = reconstruct_evidence(ROOT, case, role="mutant")
    contracts = load_ground_truth(ROOT, case).contracts
    old, new = evidence(SYSTEM, "baseline"), evidence(SYSTEM, MID)
    result: Row = {
        key: {
            "only_in_baseline": sorted(set(old[key]) - set(new[key])),
            "only_in_mutant": sorted(set(new[key]) - set(old[key])),
        }
        for key in old
    }
    result["1"] = compare(base, mutant)
    result["paired"] = {
        name: attribute_changes(left, right, contracts, matched_descriptors=True).model_dump(
            mode="json"
        )
        for name, left, right in (
            ("non_runtime", before.non_runtime, after.non_runtime),
            ("runtime", before.runtime, after.runtime),
            ("fused", before.fused, after.fused),
        )
    }
    result["ecac"] = {
        role: {
            intent.value: assess_document(
                views.fused, contracts, policy=Policy(intent=intent, scope_id=f"{MID}/{role}")
            )[0].model_dump(mode="json")
            for intent in Intent
        }
        for role, views in (("baseline", before), ("mutant", after))
    }
    return result


def publish(entries: list[Row], previous: list[Row]) -> None:
    base, mutant = verified_pair(entries, previous)
    case = make_case(SYSTEM, MID, base, mutant)
    case_path = design(case, SUPPLEMENT)
    roster = load_corpus_manifest(ROOT)
    with (ROOT / REPORT / "inventory.csv").open(encoding="utf-8") as stream:
        inventory: list[Row] = list(csv.DictReader(stream))
    inventory.append(
        {
            "mutation": MID,
            "system": SYSTEM,
            "status": "verified fresh",
            "commit": PINS[SYSTEM],
            "patch_sha256": sha(ROOT / roster.require(MID).patch),
            "case": case_path,
            "exclusion": "",
        }
    )
    cases = [row["case"] for row in inventory]
    counts = Counter(row["system"] for row in inventory)
    if (
        counts != {"astronomy-shop": 11, "eshop": 11, "teastore": 11}
        or tuple(cases[:-1]) != load_suite_definition(ROOT / DESIGN / "master-suite.yaml").cases
        or {(r["system"], r["mutation"]) for r in inventory}
        != {(i.system_id, i.mutation_id) for i in roster.implementations}
    ):
        raise ValueError("Unexpected study roster")
    suite = {"schema_version": "1.0", "suite_id": "study-acquisition-v2", "cases": cases}
    put(SUPPLEMENT / "master-suite.yaml", yaml.safe_dump(suite, sort_keys=False).encode())
    table("inventory.csv", inventory, SUPPLEMENT_REPORT)
    dump(SUPPLEMENT_REPORT / "attempts.json", entries)
    dump(SUPPLEMENT_REPORT / "observations.json", {MID: analyze(case, base, mutant)})
    manifest = json.loads((ROOT / REPORT / "suite-manifest.json").read_bytes())
    manifest.append(
        build_case_input_manifest(root=ROOT, case_file=case_path).model_dump(mode="json")
    )
    dump(SUPPLEMENT_REPORT / "suite-manifest.json", manifest)
    print(f"{len(cases)} unique cases, {dict(counts)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="Admit the completed local pair")
    args = parser.parse_args()
    verify_inputs(ROOT)
    validate_supplement(ROOT)
    previous = verify_frozen(DESIGN, REPORT)
    if args.freeze and not (ROOT / SUPPLEMENT_REPORT / "hashes.json").exists():
        entries, _ = collect(False, supplement=True)
        publish(entries, previous)
        freeze_hashes(SUPPLEMENT, SUPPLEMENT_EVIDENCE, SUPPLEMENT_REPORT)
    else:
        entries = verify_frozen(SUPPLEMENT, SUPPLEMENT_REPORT)
        base, mutant = verified_pair(entries, previous)
        case = make_case(SYSTEM, MID, base, mutant)
        if read(SUPPLEMENT_REPORT / "observations.json") != {MID: analyze(case, base, mutant)}:
            raise ValueError("Paired comparison differs from the release")
        print("Verified the TS-M11 pair and reproduced its observations")


if __name__ == "__main__":
    main()
