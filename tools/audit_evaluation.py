"""Tie the paired evaluation roster to the verified primary executions and all prior attempts."""

import csv
import json
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import yaml
from freeze_acquisition import ROOT, verify_frozen
from freeze_supplement import verified_pair

from archdrift.experiments.acquisition import (
    DESIGN as V1,
)
from archdrift.experiments.acquisition import (
    REPORT as FIRST,
)
from archdrift.experiments.acquisition import (
    SUPPLEMENT_REPORT as SECOND,
)
from archdrift.experiments.acquisition import (
    TRACE,
    check_pair,
    check_snapshot,
    sha,
    verify_inputs,
)
from archdrift.experiments.corpus import (
    FREEZE,
    PROFILE,
    REVIEW,
    SUPPLEMENT,
    SUPPLEMENT_LOCK,
    SUPPLEMENT_PLAN,
    validate_supplement,
)
from archdrift.experiments.evaluation import (
    DESIGN,
    FULL,
    INPUTS,
    ROLES,
    Capture,
    Pair,
    Row,
    assess_pair,
    edges,
    encode,
    inputs,
    roster,
)
from archdrift.experiments.evaluation_metrics import flatten
from archdrift.experiments.evaluation_replay import document, table
from archdrift.experiments.paired import LOCK, audit_suite
from archdrift.experiments.recorded_paths import published_path
from archdrift.experiments.runner import RuntimeEvidenceConfig
from archdrift.experiments.subjects import load_subject_lock
from archdrift.experiments.suite import load_suite_definition
from archdrift.model.mutation_implementation import load_corpus_manifest


def locked_inputs() -> dict[str, str]:
    files = verify_inputs(ROOT)
    validate_supplement(ROOT)
    for path in (FREEZE, SUPPLEMENT_LOCK):
        locked = json.loads((ROOT / path).read_bytes())
        files.update({published_path(k): v for k, v in locked.items()})
    for path in (FIRST / "hashes.json", SECOND / "hashes.json"):
        files.update(json.loads((ROOT / path).read_bytes()))
    for path in (
        INPUTS,
        Path("evidence/study/public-metadata.json"),
        FIRST / "hashes.json",
        SECOND / "hashes.json",
        DESIGN / "master-suite.yaml",
        DESIGN / "protocol.yaml",
        Path("cases/real-evidence.yaml"),
        Path(LOCK),
        PROFILE,
    ):
        files[path.as_posix()] = sha(ROOT / path)
    return files


def attempts(out: Path) -> dict[tuple[str, int], tuple[Row, Row]]:
    first = verify_frozen(V1, FIRST)
    second = verify_frozen(SUPPLEMENT, SECOND)
    verified_pair(second, first)
    index = {}
    log = []
    for version, records in ((V1, first), (SUPPLEMENT, second)):
        for r in records:
            s = r["start"]
            outcome = r["outcome"]
            valid = outcome["valid"]
            if valid == bool(r["exclusion"]):
                raise ValueError("Attempt accounting mismatch")
            if valid and s["run"]:
                base = next(b for b in records if b["source"] + "/raw" == s["baseline"])
                key = s["mutation"], s["run"]
                if not base["outcome"]["valid"] or key in index:
                    raise ValueError(f"Invalid primary or repeat {key}")
                check_pair(s, base["start"], r["record"], base["record"])
                index[key] = base, r
            elapsed = (
                datetime.fromisoformat(outcome["ended"]) - datetime.fromisoformat(s["started"])
            ).total_seconds()
            log.append(
                dict(
                    version=version.name,
                    system=s["system"],
                    owner=s["mutation"],
                    profile=s["profile"],
                    run=s["run"],
                    role=s["role"],
                    valid=valid,
                    attempt=r["source"],
                    frozen=r["path"],
                    start=s["started"],
                    end=outcome["ended"],
                    elapsed_including_queue_s=elapsed,
                    exclusion=r["exclusion"],
                    retry=s["retry_reason"],
                    postprocessing=r.get("record", {}).get("postprocessing"),
                    trace_sha256=outcome["hashes"].get(TRACE),
                )
            )
    table(out / "acquisition-attempts.csv", log)
    document(
        out / "acquisition-notes.json",
        {
            v.name: yaml.safe_load((ROOT / v / "operations.yaml").read_bytes())
            for v in (V1, SUPPLEMENT)
        },
    )
    return index


def execution_paths(base: Row, mut: Row) -> tuple[str, str]:
    return base["path"] + "/" + TRACE, mut["path"] + "/" + TRACE


def repetitions(
    out: Path, pairs: list[Pair], index: dict[tuple[str, int], tuple[Row, Row]]
) -> None:
    plan = yaml.safe_load((ROOT / V1 / "protocol.yaml").read_bytes())
    runs = []
    for mid in sorted(plan["repetitions"]):
        pair = next(p for p in pairs if p.mid == mid)
        for run in range(1, plan["total_per_selected_case"] + 1):
            b, m = index[mid, run]
            left, right = execution_paths(b, m)
            runtime = RuntimeEvidenceConfig(otlp_files=(right,), baseline_otlp_files=(left,))
            current = replace(pair, case=pair.case.model_copy(update={"runtime": runtime}))
            for result in assess_pair(
                current,
                inputs(ROOT, current, "baseline"),
                inputs(ROOT, current, "mutant"),
                PROFILE.stem,
                run=run,
            ):
                if result.row["view"] in ("Runtime", FULL):
                    runs.append(
                        dict(
                            **flatten(result),
                            condition=m["start"]["profile"],
                            baseline_trace=left,
                            mutant_trace=right,
                            baseline_digest=sha(ROOT / left),
                            mutant_digest=sha(ROOT / right),
                        )
                    )
    table(out / "workload-runs.csv", runs)


def inspect_inputs(out: Path) -> tuple[list[Pair], dict[str, Capture]]:
    files = locked_inputs()
    index = attempts(out)
    original, historical_cases = audit_suite(ROOT)
    pairs = roster(ROOT)
    current = load_suite_definition(ROOT / DESIGN / "master-suite.yaml")
    previous = load_suite_definition(ROOT / SUPPLEMENT / "master-suite.yaml")
    roster_file = SECOND / "inventory.csv"
    with (ROOT / roster_file).open(encoding="utf-8") as stream:
        inventory = list(csv.DictReader(stream))
    manifest = load_corpus_manifest(ROOT)
    pins = {s.id: s.commit for s in load_subject_lock(ROOT / LOCK).subjects}
    if (
        current.cases != previous.cases
        or current.cases != tuple(row["case"] for row in inventory)
        or Counter(p.case.system_id for p in pairs)
        != {"astronomy-shop": 11, "eshop": 11, "teastore": 11}
        or {p.mid for p in pairs} != {item.mutation_id for item in manifest.implementations}
        or {p.mid for p in pairs if not p.historical} != {mid for mid, n in index if n == 1}
        or tuple(p.historical for p in pairs if p.historical) != original.cases
        or [p.case for p in pairs if p.historical] != historical_cases
    ):
        raise ValueError("Master suite is inconsistent with prior releases")
    availability: list[Row] = []
    catalog = []
    ledger = []
    captures = {}
    reuse: dict[str, list[str]] = defaultdict(list)
    for pair, row in zip(pairs, inventory, strict=True):
        case = pair.case
        mid = pair.mid
        sid = case.system_id
        impl = manifest.require(mid)
        truth = pair.truth
        oracle = truth.oracle
        audit = pair.historical
        review = pair.review
        status = "historical" if audit else "verified fresh"
        if (
            (mid, sid, pair.pin, status)
            != (row["mutation"], row["system"], row["commit"], row["status"])
            or sid != impl.system_id
            or pins[sid] != pair.pin
            or case.mutation_oracle != impl.oracle
            or row["patch_sha256"] != sha(ROOT / impl.patch)
            or oracle.schema_version != "1.0"
            or bool(review) == bool(audit)
            or truth.baseline_conformance.violated_contract_ids
            or truth.baseline_conformance.not_evaluable_contract_ids
            or (audit and audit.missing)
        ):
            raise ValueError(f"Unverified design {mid}")
        if review:
            base, mut = index[mid, 1]
            if (
                execution_paths(base, mut) != tuple(pair.files(role)[2] for role in ROLES)
                or review.profile != PROFILE.stem
                or review.contract not in pair.targets
            ):
                raise ValueError(f"Wrong profile or primary {mid}")
        profile = "historical" if audit else index[mid, 1][1]["start"]["profile"]
        catalog.append(
            dict(
                system=sid,
                mutation=mid,
                case=row["case"],
                status=status,
                pin=pair.pin,
                patch=impl.patch,
                patch_sha256=row["patch_sha256"],
                oracle=impl.oracle,
                oracle_version=oracle.schema_version,
                oracle_sha256=sha(ROOT / impl.oracle),
                reference=case.baseline_graph,
                contracts=case.contract_document,
                additions=edges(oracle.expected_delta.added_relation_identities),
                removals=edges(oracle.expected_delta.removed_relation_identities),
                violations="|".join(sorted(pair.targets)),
                types="|".join(
                    sorted({truth.contracts.get_contract(k).type for k in pair.targets})
                ),
                runtime_profile=profile,
                description=oracle.description,
            )
        )
        ledger.append(
            dict(
                mutation=mid,
                review=(SUPPLEMENT_PLAN if mid == "TS-M11" else REVIEW).as_posix()
                if review
                else impl.oracle,
                intent=review.intent if review else "STRUCTURAL",
                rationale=oracle.rationale,
                reviewed_target=review.contract if review else None,
                anchors=encode([s.model_dump() for s in review.source_checks]) if review else None,
                planned_check=review.validation if review else None,
                workload=review.workload if review else None,
                limits=review.unresolved
                if review
                else "Legacy structural labels only. No separate family review.",
                model_check="digests verified, graph edit and contract labels consistent",
                execution="verified frozen pair" if review else "historical record, see inventory",
            )
        )
        for role in ROLES:
            snapshot, source, trace = pair.files(role)
            if not audit:
                path = check_snapshot(
                    ROOT, sid, "baseline" if role == "baseline" else mid, pair.pin
                )
                if path.as_posix() != snapshot:
                    raise ValueError(f"Wrong snapshot for {mid}")
            if trace not in captures:
                captures[trace] = Capture.read(ROOT / trace)
            cap = captures[trace]
            if role == "baseline":
                reuse[cap.sha256].append(mid)
            meta = Path(source).with_name("acquisition.json")
            record = json.loads((ROOT / meta).read_bytes())
            stats = record["scans"]
            if audit:
                info = audit.baseline if role == "baseline" else audit.mutant
                execution = info.files.execution
                workload = info.workload_passed
                trace_ok = info.trace_hash_in_record
                patch_ok = info.patch_hash_in_record
            else:
                execution = Path(trace).with_name("execution.json").as_posix()
                operational = json.loads((ROOT / execution).read_bytes())
                workload = operational["execution_valid"]
                trace_ok = (
                    operational.get("trace_sha256") or operational["artifacts_sha256"][TRACE]
                ) == cap.sha256
                patch_ok = True if operational.get("patch_sha256") else None
            if workload is False or any(
                sha(ROOT / f) != files[f] for f in (snapshot, source, trace, execution)
            ):
                raise ValueError(f"Invalid evidence for {mid}/{role}")
            availability.append(
                dict(
                    system=sid,
                    mutation=mid,
                    role=role,
                    profile=profile,
                    original="not acquired"
                    if not audit
                    else "all"
                    if pair.original_source
                    else "no source roots",
                    expanded="all",
                    snapshot=snapshot,
                    expanded_source=source,
                    source_acquisition=meta.as_posix(),
                    roots=len(stats),
                    unresolved=sum(not r.get("resolved") for r in record["resolution"]["results"]),
                    runtime=trace,
                    runtime_sha256=cap.sha256,
                    traces=len(cap.sizes),
                    spans=sum(cap.sizes.values()),
                    baseline_sha256=sha(ROOT / pair.files("baseline")[2]),
                    execution=execution,
                    workload_verified=workload,
                    trace_hash_in_record=trace_ok,
                    patch_hash_in_record=patch_ok,
                    matched_descriptors=audit.matched_descriptors if audit else True,
                )
            )
    for item in availability:
        item["shared_baseline_group"] = "|".join(sorted(reuse[item["baseline_sha256"]]))
    table(out / "mutation-catalog.csv", catalog)
    table(out / "ground-truth-review.csv", ledger)
    table(out / "evidence-inventory.csv", availability)
    document(out / "input-hashes.json", files)
    repetitions(out, pairs, index)
    return pairs, captures
