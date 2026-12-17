"""Verify independent captures before publishing the separate acquisition evidence and suite."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from archdrift.analysis.ecac import FAMILY, Intent, Policy, assess_document
from archdrift.analysis.normalize import CanonicalRelationCandidate, canonicalize_observation
from archdrift.experiments.acquisition import (
    DESIGN,
    EVIDENCE,
    PROTOCOL,
    REPORT,
    SUPPLEMENT_EVIDENCE,
    TRACE,
    attempt_outcome,
    check_pair,
    check_snapshot,
    sha,
    spans,
    verify_execution,
    verify_inputs,
)
from archdrift.experiments.corpus import (
    COUNTS,
    SUPPLEMENT_LOCK,
    SUPPLEMENT_PLAN,
    extension_ids,
    planned_case,
    reviews,
)
from archdrift.experiments.evidence_snapshot import load_observation_snapshot
from archdrift.experiments.paired import LOCK, audit_suite
from archdrift.experiments.runner import CaseDefinition, load_ground_truth, reconstruct_evidence
from archdrift.experiments.subjects import load_subject_lock
from archdrift.experiments.suite import build_case_input_manifest, load_suite_definition
from archdrift.model.mutation_implementation import load_corpus_manifest

ROOT = Path(__file__).resolve().parents[1]
LOCAL = Path("results/runtime/acquisition-v1")
CONFIG = yaml.safe_load((ROOT / PROTOCOL).read_bytes())
PINS = {s.id: s.commit for s in load_subject_lock(ROOT / LOCK).subjects}
PROFILES = {mid: key for key, group in CONFIG["profiles"].items() for mid in group}
REPEAT = CONFIG["repetitions"]
type Row = dict[str, Any]


def read(path: Path) -> Row:
    doc: Row = json.loads((ROOT / path).read_bytes())
    return doc


def put(path: Path, data: bytes) -> None:
    target = ROOT / path
    if target.exists():
        if target.read_bytes() != data:
            raise ValueError(f"Refusing to replace {path}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(data)


def dump(path: Path, data: object) -> None:
    put(path, (json.dumps(data, sort_keys=True, indent=2) + "\n").encode())


def table(name: str, rows: list[Row], report_dir: Path = REPORT) -> None:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    put(report_dir / name, stream.getvalue().encode())


def design(case: CaseDefinition, folder: Path = DESIGN) -> str:
    path = folder / case.system_id / f"{case.variant}.yaml"
    put(path, yaml.safe_dump(case.model_dump(mode="json"), sort_keys=False).encode())
    return path.as_posix()


def jobs() -> dict[tuple[str, str], tuple[str, int]]:
    roster = {}
    for profile, group in {**CONFIG["profiles"], "tea-extra": ["TS-M10"]}.items():
        roster[profile, "baseline"] = group[0], 0
        for mid in group:
            count = 1 if mid not in REPEAT else (2 if mid == "TS-M10" else 3)
            for n in [3] if profile == "tea-extra" else range(1, count + 1):
                roster[profile, f"{mid}-{n}"] = mid, n
    return roster


def deployment(raw: Path) -> Row:
    resources = read(raw / "aspire-resources.json")["resources"]
    states = {r["displayName"]: r["state"] for r in resources}
    return {
        "before_checkout": states,
        "after_checkout": read(raw / "states.json")
        if (ROOT / raw / "states.json").is_file()
        else None,
        "images": {
            r["displayName"]: r["properties"]["container.image"]
            for r in resources
            if r["resourceType"] == "Container"
        },
        "span_limit": 1000,
        "span_count": len(json.loads((ROOT / raw / "aspire-spans.json").read_bytes())),
    }


def teastore_deployment(raw: Path) -> Row:
    services = yaml.safe_load((raw / "compose.yaml").read_bytes())["services"]
    return {
        name: {
            "environment": {
                key: value
                for key, value in settings.get("environment", {}).items()
                if key.startswith("OTEL_")
                or key in {"REGISTRY_HOST", "DB_HOST", "JAVA_TOOL_OPTIONS", "AUTH_ADDR"}
            },
            "image": settings["image"],
            "ports": settings.get("ports", []),
        }
        for name, settings in services.items()
    }


def collect(
    progress: bool, *, supplement: bool = False
) -> tuple[list[Row], dict[tuple[str, str], Row]]:
    if supplement:
        roster = {("tea", "baseline"): ("TS-M11", 0), ("tea", "TS-M11-1"): ("TS-M11", 1)}
        plan, evidence_dir = SUPPLEMENT_PLAN, SUPPLEMENT_EVIDENCE
    else:
        roster = jobs()
        plan, evidence_dir = PROTOCOL, EVIDENCE
    local = ROOT / LOCAL.with_name(plan.parent.name)
    entries = []
    valid: dict[tuple[str, str], Row] = {}
    seen: set[tuple[str, str]] = set()
    operations = yaml.safe_load((ROOT / plan.parent / "operations.yaml").read_bytes())
    exclusions = operations["exclusions"]
    for attempt in sorted(
        local.glob("*/*/attempt-*"),
        key=lambda p: (p.parent.name != "baseline", p.as_posix()),
    ):
        profile, job, label = attempt.relative_to(local).parts
        key = profile, job
        mid, index = roster[key]
        if not (attempt / "outcome.json").is_file():
            if progress:
                continue
            raise ValueError(f"Pending attempt {attempt}")
        start, outcome = read(attempt / "start.json"), attempt_outcome(attempt)
        log = (attempt / "run.log").read_bytes()
        late = operations.get("appended_logs", {}).get(attempt.relative_to(local).as_posix())
        if late:
            if outcome["valid"] or hashlib.sha256(log).hexdigest() != late["final_sha256"]:
                raise ValueError(f"Invalid appended log {attempt}")
            log = log[: late["original_bytes"]]
        raw = attempt / "raw"
        hashes = {p.name: sha(p) for p in raw.glob("*") if p.is_file()}
        if (
            start["mutation"] != mid
            or start["profile"] != profile
            or index != start["run"]
            or start["protocol_sha256"] != sha(ROOT / plan)
            or key in valid
            or bool(start["retry_reason"]) != (label != "attempt-01")
            or hashes != outcome["hashes"]
            or hashlib.sha256(log).hexdigest() != outcome["log_sha256"]
        ):
            raise ValueError(f"Attempt mismatch {attempt}")
        dest = evidence_dir / start["system"] / "runtime" / profile / job / label
        relative = attempt.relative_to(ROOT)
        reason = exclusions.get(attempt.relative_to(local).as_posix())
        row: Row = {
            "source": relative.as_posix(),
            "path": dest.as_posix(),
            "start": start,
            "outcome": outcome,
            "log_append": late,
            "exclusion": reason,
            "workload_events": [
                s.strip()
                for s in (attempt / "run.log")
                .read_text(encoding="utf-8", errors="replace")
                .splitlines()
                if s.startswith(("[WAIT] checkout", "[OK] deterministic checkout"))
                or ("Retry #" in s or "flaky" in s)
            ],
        }
        if outcome["valid"]:
            if reason or outcome["reason"]:
                raise ValueError("Cannot exclude a valid execution")
            record = verify_execution(ROOT, raw, start, hashes)
            ids = spans(raw / TRACE)
            if seen & ids:
                raise ValueError(f"Shared spans in independent capture {attempt}")
            seen.update(ids)
            row["spans"] = len(ids)
            row["record"] = record
            if start["system"] == "eshop":
                row["deployment"] = deployment(raw)
                if (raw / "order-processor.json").exists():
                    records = json.loads((raw / "order-processor.json").read_bytes())
                    row["stock_log_messages"] = [
                        entry["message"]
                        for entry in records
                        if "Stock confirmed for order" in entry.get("message", "")
                    ]
            elif start["system"] == "teastore":
                row["deployment"] = teastore_deployment(raw)
            valid[key] = row
            if index:
                baseline = valid[profile, "baseline"]
                if start["baseline"] != baseline["source"] + "/raw":
                    raise ValueError("Invalid baseline path")
                check_pair(start, baseline["start"], record, baseline["record"])
                if start["system"] == "astronomy-shop" and (
                    hashes["readiness.yaml"] != baseline["outcome"]["hashes"]["readiness.yaml"]
                ):
                    raise ValueError("Different startup settings")
                if start["system"] == "teastore" and (
                    hashes["collector.yaml"] != baseline["outcome"]["hashes"]["collector.yaml"]
                ):
                    raise ValueError("Different collector")
                if start["system"] == "teastore":
                    expected = teastore_deployment(ROOT / baseline["source"] / "raw")
                    if mid == "TS-M06":
                        del expected["image"]["environment"]["REGISTRY_HOST"]
                    elif mid in {"TS-M07", "TS-M08"}:
                        target = "auth" if mid == "TS-M07" else "image"
                        expected[target]["environment"]["DB_HOST"] = "db"
                    elif mid == "TS-M09":
                        expected["image"]["ports"] = ["127.0.0.1::8080"]
                    elif mid == "TS-M11":
                        expected["image"]["environment"]["AUTH_ADDR"] = "http://auth:8080"
                    if expected != row["deployment"]:
                        raise ValueError(f"Incompatible TeaStore deployment {mid}")
                if start["system"] == "eshop" and (
                    row["deployment"]["images"] != baseline["deployment"]["images"]
                ):
                    raise ValueError("Different eShop resources")
        elif not reason and not progress:
            raise ValueError(f"Missing exclusion reason {relative}")
        if not progress:
            for name in ("start.json", "outcome.json"):
                put(dest / name, (attempt / name).read_bytes())
            if late or (attempt / "review.json").exists():
                put(dest / "run.log.txt", (attempt / "run.log").read_bytes())
            if (attempt / "review.json").exists():
                for name in ("review.json", "docker-events.jsonl", "runner.py.txt"):
                    put(dest / name, (attempt / name).read_bytes())
                put(dest / "traces.otlp.jsonl", (raw / "traces.otlp.jsonl").read_bytes())
            for name in (
                TRACE,
                "execution.json",
                "detector.json",
                "collector.yaml",
                "readiness.yaml",
                "profile.yaml",
                "states.json",
                "routes.yaml",
                "offsets.txt",
                "bindings.txt",
            ):
                if name in hashes:
                    put(dest / name, (raw / name).read_bytes())
        entries.append(row)
    if not progress:
        attempted = {(r["start"]["profile"], Path(r["source"]).parent.name) for r in entries}
        for profile, job in roster.keys() - attempted:
            mid, index = roster[profile, job]
            if (profile, "baseline") in valid and (
                index == 1 or (profile, f"{mid}-{index - 1}") in valid
            ):
                raise ValueError(f"Unattempted execution {profile}/{job}")
            if not index:
                raise ValueError(f"Unattempted baseline {profile}")
    return entries, valid


def evidence(system: str, variant: str) -> dict[str, list[str]]:
    path = check_snapshot(ROOT, system, variant, PINS[system])
    families: dict[str, set[str]] = {"DECLARED": set(), "POTENTIAL": set()}
    for observation in load_observation_snapshot(ROOT / path).observations:
        c = canonicalize_observation(observation)
        key = (
            " ".join(c.identity)
            if isinstance(c, CanonicalRelationCandidate)
            else "node " + c.identity
        )
        for e in c.evidence:
            families[FAMILY[e.type].value].add(key)
    return {k: sorted(v) for k, v in families.items()}


def controls() -> list[Row]:
    rows = []
    for system in COUNTS:
        mid = extension_ids(ROOT, system)[0]
        case = planned_case(ROOT, system, mid)
        base = check_snapshot(ROOT, system, "baseline", PINS[system])
        benign = check_snapshot(ROOT, system, "benign", PINS[system])
        descriptor = read(base.with_name("acquisition.json"))["descriptor"]
        source = ROOT / "subjects" / system
        raw = subprocess.check_output(
            ["git", "show", f"{PINS[system]}:{descriptor}"], cwd=source, timeout=30
        )
        text = raw.decode("utf-8-sig")
        binding = ""
        if system == "astronomy-shop":
            env = subprocess.check_output(
                ["git", "show", f"{PINS[system]}:.env"], cwd=source, timeout=30
            )
            if (
                "AD_ADDR" in yaml.safe_load(text)["services"]["frontend"]["environment"]
                and b"AD_ADDR=ad:" in env
            ):
                binding = "frontend AD_ADDR resolves to ad"
        elif system == "teastore":
            if (
                yaml.safe_load(text)["services"]["image"]["environment"]["REGISTRY_HOST"]
                == "registry"
            ):
                binding = "image REGISTRY_HOST names registry"
        elif re.search(r'var webHooksApi = [^;]*\("webhooks-api"\)', text) and re.search(
            r'var webhooksClient = [^;]*\("webhooksclient",[^;]*\.WithReference\(webHooksApi\)',
            text,
        ):
            binding = "webhooksclient WithReference(webHooksApi)"
        if not binding:
            raise ValueError(f"Missing independent control verification for {system}")
        truth = load_ground_truth(ROOT, case)
        config = CaseDefinition.model_validate(
            {**case.model_dump(), "baseline_non_runtime": {"observation_files": [base.as_posix()]}}
        )
        view = reconstruct_evidence(
            ROOT, config, role="baseline", revision=PINS[system]
        ).non_runtime
        contract = reviews(ROOT)[mid].contract
        result = next(
            a
            for a in assess_document(
                view,
                truth.contracts,
                policy=Policy(intent=Intent.DECLARED, scope_id=base.as_posix()),
            )
            if a.contract_id == contract
        )
        rows.append(
            {
                "system": system,
                "kind": "verified baseline declaration",
                "input": base.as_posix(),
                "contract": contract,
                "verification": binding,
                "result": result.verdict.value,
            }
        )
        left = read(base.with_name("acquisition.json"))
        right = read(benign.with_name("acquisition.json"))
        if left["descriptor_sha256"] == right["descriptor_sha256"]:
            raise ValueError(f"Unchanged descriptor for {system}")
        same = evidence(system, "baseline") == evidence(system, "benign")
        rows.append(
            {
                "system": system,
                "kind": "benign offline",
                "input": benign.as_posix(),
                "contract": "",
                "verification": f"comment appended to {descriptor}",
                "result": "same nodes and edges" if same else "changed nodes or edges",
            }
        )
    return rows


def diagnostic(row: Row) -> Row:
    path = Path(row["path"]) / "detector.json"
    if not (ROOT / path).is_file():
        return {"detector_error": "No diagnostic output"}
    data = read(path)
    if data["trace_sha256"] != row["outcome"]["hashes"][TRACE]:
        raise ValueError(f"Detector input mismatch {path}")
    return data


def compare(base: Row, current: Row) -> Row:
    before, after = diagnostic(base), diagnostic(current)
    if "detector_error" in before or "detector_error" in after:
        return {"baseline": before, "mutant": after, "assessment": "unavailable"}
    first = {" ".join(edge) for edge in before["observed"]}
    second = {" ".join(edge) for edge in after["observed"]}
    additions = {
        " ".join(c["relation"]) for c in after["checks"] if c["operation"] == "ADD_RELATION"
    }
    return {
        "runtime_only_in_mutant": sorted(second - first),
        "runtime_only_in_baseline": sorted(first - second),
        "other_new_observations": sorted(second - first - additions),
        "expected_additions_seen": sorted(additions & second),
        "expected_additions_not_seen": sorted(additions - second),
        "pre_existing": sorted(additions & first),
        "removal_checks": [c for c in after["checks"] if c["operation"] == "REMOVE_RELATION"],
    }


def make_case(system: str, mid: str, base: Row, initial: Row) -> CaseDefinition:
    before = check_snapshot(ROOT, system, "baseline", PINS[system])
    after = check_snapshot(ROOT, system, mid, PINS[system])
    runtime = [Path(r["path"]) for r in (base, initial)]
    references = [
        before.with_name("acquisition.json"),
        after.with_name("acquisition.json"),
        SUPPLEMENT_PLAN if mid == "TS-M11" else PROTOCOL,
        Path(f"mutations/patches/{system}/{mid}.patch"),
    ]
    if mid == "TS-M11":
        references.append(SUPPLEMENT_LOCK)
    references.extend(
        p / file for p in runtime for file in ("start.json", "outcome.json", "execution.json")
    )
    references.extend(p / "review.json" for p in runtime if (ROOT / p / "review.json").is_file())
    return CaseDefinition.model_validate(
        {
            **planned_case(ROOT, system, mid).model_dump(),
            "baseline_non_runtime": {"observation_files": [before.as_posix()]},
            "non_runtime": {"observation_files": [after.as_posix()]},
            "runtime": {
                "baseline_otlp_files": [(runtime[0] / TRACE).as_posix()],
                "otlp_files": [(runtime[1] / TRACE).as_posix()],
            },
            "provenance_files": [p.as_posix() for p in references],
        }
    )


def report(
    entries: list[Row],
    inventory: list[Row],
    diagnostics: dict[str, Row],
    selected: list[Row],
    checks: list[Row],
) -> None:
    fresh = sum(r["status"] == "verified fresh" for r in inventory)
    valid = [r for r in entries if r["outcome"]["valid"]]
    baselines = sum(r["start"]["role"] == "baseline" for r in valid)
    repeats = sum(r["valid"] and r["run"] > 1 for r in selected)
    lines = [
        "# Acquisition results",
        "",
        f"The suite admits **{16 + fresh}/32 unique mutations**. It preserves the 16 historical "
        f"cases and includes {fresh}/16 new primary runs. There are {repeats}/6 valid "
        f"additional executions and {baselines}/6 valid fresh baselines.",
        "",
        f"Of {len(entries)} recorded attempts, {len(valid)} met the operational criteria. "
        f"{len(entries) - len(valid)} failed, including failures before deployment. "
        "One of the admitted baselines was normalized offline from its fresh Kafka-profile "
        "capture after a diagnostic timeout. See [methods and limitations](method.md) and "
        "[all attempts](attempts.json).",
        "",
        "## Primary runs",
        "",
        "The fractions count expected additions observed in the mutant trace. The "
        "denominator is the number of added relations specified for that mutation. "
        "These are trace diagnostics. A missing call cannot confirm a removal. "
        "The [paired observations](observations.json) preserve additional changes, "
        "baseline overlap, source observations and declarations.",
        "",
        "| Mutation | Profile | Execution | Expected additions seen | Other mutant-only edges |",
        "|---|---|---|---|---|",
    ]

    def display(result: Row) -> str:
        if "expected_additions_seen" not in result:
            return "unavailable"
        seen = len(result["expected_additions_seen"])
        count = seen + len(result["expected_additions_not_seen"])
        return f"{seen}/{count}" if count else "removal inconclusive"

    for entry in inventory:
        mid = entry["mutation"]
        if mid in diagnostics:
            result = diagnostics[mid].get("1", {})
            other = (
                len(result["other_new_observations"])
                if "other_new_observations" in result
                else "unavailable"
            )
            lines.append(
                f"| {mid} | {PROFILES[mid]} | {entry['status']} | {display(result)} | {other} |"
            )
    lines.extend(
        [
            "",
            "## Planned independent runs",
            "",
            "Run 1 is the primary execution. TS-M10 run 3 has a second product request "
            "and a separate matching baseline. Fractions use the same diagnostic as above.",
            "",
            "| Mutation | Valid runs | Run 1 | Run 2 | Run 3 |",
            "|---|---|---|---|---|",
        ]
    )
    for mid in sorted(REPEAT):
        total = sum(r["valid"] for r in selected if r["mutation"] == mid)
        values = " | ".join(display(diagnostics[mid].get(n, {})) for n in ("1", "2", "3"))
        lines.append(f"| {mid} | {total}/3 | {values} |")
    lines.extend(["", "## Separate controls", ""])
    for row in checks:
        label = row["contract"] or row["kind"]
        lines.append(f"- {row['system']} · {label} · {row['result']}")
    lines.extend(
        [
            "",
            "## Offline verification in PowerShell",
            "",
            "```powershell",
            "& .\\results\\study\\acquisition-v1\\reproduce.ps1",
            "```",
            "",
        ]
    )
    put(REPORT / "report.md", "\n".join(lines).encode())


def publish(entries: list[Row], valid: dict[tuple[str, str], Row]) -> None:
    audit, historical = audit_suite(ROOT)
    if len(historical) != 16 or any(c.missing for c in audit.cases):
        raise ValueError("Incomplete historical suite")
    paths = {c.variant: design(c) for c in historical}
    roster = load_corpus_manifest(ROOT, include_supplement=False)
    inventory: list[Row] = []
    baselines: list[Row] = []
    robustness: list[Row] = []
    diagnostics: dict[str, Row] = {}
    for implementation in sorted(roster.implementations, key=lambda r: r.mutation_id):
        mid, system = implementation.mutation_id, implementation.system_id
        profile = PROFILES.get(mid)
        status = "historical"
        reason = ""
        if profile:
            first = valid.get((profile, f"{mid}-1"))
            if first:
                status = "verified fresh"
                case = make_case(system, mid, valid[profile, "baseline"], first)
                load_ground_truth(ROOT, case)
                paths[mid] = design(case)
            else:
                status = "operational failure"
                job = f"{mid}-1" if (profile, "baseline") in valid else "baseline"
                reason = next(
                    r["exclusion"]
                    for r in reversed(entries)
                    if r["start"]["profile"] == profile and Path(r["source"]).parent.name == job
                )
            base_edges = evidence(system, "baseline")
            variant_edges = evidence(system, mid)
            diagnostics[mid] = {
                k: {
                    "only_in_baseline": sorted(set(v) - set(variant_edges[k])),
                    "only_in_mutant": sorted(set(variant_edges[k]) - set(v)),
                }
                for k, v in base_edges.items()
            }
            for n in range(1, 4 if mid in REPEAT else 2):
                key = "tea-extra" if mid == "TS-M10" and n == 3 else profile
                row = valid.get((key, f"{mid}-{n}"))
                baseline = valid.get((key, "baseline"))
                if mid in REPEAT:
                    robustness.append(
                        {
                            "mutation": mid,
                            "run": n,
                            "profile": key,
                            "role": "initial" if n == 1 else "repeat",
                            "valid": bool(row),
                            "trace": row["path"] + "/" + TRACE if row else "",
                            "sha256": row["outcome"]["hashes"][TRACE] if row else "",
                        }
                    )
                if baseline:
                    baselines.append(
                        {
                            "mutation": mid,
                            "run": n,
                            "profile": key,
                            "pin": PINS[system],
                            "original": baseline["source"] + "/raw/" + TRACE,
                            "frozen": baseline["path"] + "/" + TRACE,
                            "sha256": baseline["outcome"]["hashes"][TRACE],
                            "workload": reviews(ROOT)[mid].workload
                            + (" with second product 7" if key == "tea-extra" else ""),
                            "matched": bool(row),
                            "historical_rejection": CONFIG["historical_baselines"][system],
                        }
                    )
                    if row:
                        diagnostics[mid][str(n)] = compare(baseline, row)
        inventory.append(
            {
                "mutation": mid,
                "system": system,
                "status": status,
                "commit": PINS[system],
                "patch_sha256": sha(ROOT / implementation.patch),
                "case": paths.get(mid, ""),
                "exclusion": reason,
            }
        )
    table("inventory.csv", inventory)
    table("baseline-reuse.csv", baselines)
    table("robustness.csv", robustness)
    checks = controls()
    table("controls.csv", checks)
    report(entries, inventory, diagnostics, robustness, checks)
    dump(REPORT / "attempts.json", entries)
    dump(REPORT / "observations.json", diagnostics)
    suite = DESIGN / "master-suite.yaml"
    put(
        suite,
        yaml.safe_dump(
            {
                "schema_version": "1.0",
                "suite_id": "study-acquisition-v1",
                "cases": [paths[mid] for mid in sorted(paths)],
            },
            sort_keys=False,
        ).encode(),
    )
    manifest = [
        build_case_input_manifest(root=ROOT, case_file=path).model_dump(mode="json")
        for path in load_suite_definition(ROOT / suite).cases
    ]
    dump(REPORT / "suite-manifest.json", manifest)
    print(
        f"{len(paths) - 16}/16 verified new, {len(paths)}/32 admitted, "
        f"{len(valid)}/{len(jobs())} valid runtime slots across {len(entries)} attempts"
    )


def verify_frozen(design_dir: Path, report_dir: Path) -> list[Row]:
    hashes = read(report_dir / "hashes.json")
    for path, digest in hashes.items():
        if sha(ROOT / path) != digest:
            raise ValueError(f"Changed frozen artifact {path}")
    attempts: list[Row] = json.loads((ROOT / report_dir / "attempts.json").read_bytes())
    for row in attempts:
        if row["outcome"]["valid"]:
            verify_execution(ROOT, ROOT / row["path"], row["start"], row["outcome"]["hashes"])
    suite = load_suite_definition(ROOT / design_dir / "master-suite.yaml")
    current = [
        build_case_input_manifest(root=ROOT, case_file=path).model_dump(mode="json")
        for path in suite.cases
    ]
    if current != json.loads((ROOT / report_dir / "suite-manifest.json").read_bytes()):
        raise ValueError("Frozen suite inputs changed")
    print(f"Verified {len(current)} empirical cases and {len(hashes)} {design_dir.name} artifacts")
    return attempts


def freeze_hashes(design_dir: Path, evidence_dir: Path, report_dir: Path) -> None:
    paths = [
        p
        for folder in (design_dir, evidence_dir, report_dir)
        for p in (ROOT / folder).rglob("*")
        if p.is_file() and p.name != "hashes.json"
    ]
    dump(report_dir / "hashes.json", {p.relative_to(ROOT).as_posix(): sha(p) for p in paths})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    verify_inputs(ROOT)
    if args.verify or (ROOT / REPORT / "hashes.json").is_file():
        verify_frozen(DESIGN, REPORT)
        return
    entries, valid = collect(args.progress)
    if args.progress:
        print(f"{len(valid)} valid slots from {len(entries)} completed attempts")
        return
    publish(entries, valid)
    freeze_hashes(DESIGN, EVIDENCE, REPORT)


if __name__ == "__main__":
    main()
