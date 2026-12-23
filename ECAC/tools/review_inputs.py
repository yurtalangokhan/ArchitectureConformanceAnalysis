"""Validate the closed review round and prepare private inputs for the frozen importer."""

import argparse
import csv
import json
import re
import shutil
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

from completeness_evaluation import read
from completeness_pins import EVIDENCE
from declaration_agreement import COMPLETED, UNRESOLVED, compare, extract_csv
from supplementary_analysis import ARCHIVE
from supplementary_artifacts import check
from supplementary_validation import KEY, SAT, by_id, catalog, index, submitted

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import Row
from archdrift.experiments.evaluation_replay import document

ADJ = "adjudication-normalized.csv"
# Meeting record supplied by the coordinator. Used only to check the returned data.
EXPECTED = {
    UNRESOLVED: {"AS-M02", "AS-M04"},
    SAT: {"AS-M08", "AS-M11", "ES-M02", "ES-M11", "TS-M11"},
    "unchanged": {"ES-M04", "TS-M02", "TS-M04"},
}


def locate(folder: Path, *names: str) -> Path:
    for name in names:
        if (folder / name).is_file():
            return folder / name
    raise FileNotFoundError(folder / names[0])


def normalize(src: Path, dst: Path) -> None:
    """Unwrap one outer Excel CSV cell only when it yields the exact header width."""
    if zipfile.is_zipfile(src):
        extract_csv(src, dst)
        return
    with src.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream, strict=True))
    check(bool(rows), f"Empty {src.name}")
    for i, row in enumerate(rows):
        if len(row) == 1:
            row = rows[i] = next(csv.reader(row, strict=True))
        check(len(row) == len(rows[0]) > 1, f"Malformed {src.name} record {i + 1}")
    check(all(rows[0]) and len(set(rows[0])) == len(rows[0]), "Blank or duplicate column")
    with dst.open("x", encoding="utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    with dst.open(encoding="utf-8", newline="") as stream:
        check(rows == list(csv.reader(stream, strict=True)), "CSV normalization changed fields")


def consensus(path: Path) -> list[Row]:
    """Check each target before allowing the mutation-keyed hypothetical scenario."""
    tasks = by_id(ARCHIVE / "validation/adjudication-preparation.csv")
    data = submitted(path, set(tasks), designs=True)
    specs = catalog()
    result = []
    for mid, task in sorted(tasks.items()):
        decision, spec = data[mid], specs[mid]
        check(
            decision.keys() == task.keys()
            and all(
                decision[k] == v
                for k, v in task.items()
                if k not in {"final_decision", "adjudication_reason", "target_expectation"}
            ),
            f"Changed design fields for {mid}",
        )
        target, intent = task["targets"], task["proposed_intent"]
        policy = spec["policies"][target]
        edge = f"{policy['source']} CALLS {policy['target']}"
        check(
            target == spec["violations"]
            and edge == task["edit"] == spec["additions"]
            and policy.get("relation", policy.get("direct_relation")) == "CALLS"
            and (policy["type"] == "FORBIDDEN_RELATION" or policy.get("forbid_direct"))
            and intent in {"STRUCTURAL", "DECLARED"},
            f"Ambiguous target or scope for {mid}",
        )
        value = decision["target_expectation"]
        check(
            decision["final_decision"] == "revise" and mid in EXPECTED.get(value, set()),
            f"Meeting record mismatch for {mid}",
        )
        result.append(
            dict(
                mutation=mid,
                contract=target,
                proposed_intent=intent,
                final_decision=decision["final_decision"],
                target_expectation=value,
                sensitivity_use={
                    SAT: "hypothetical structural substitution only",
                    UNRESOLVED: "exclude target only",
                    "unchanged": "retain structural label",
                }[value],
            )
        )
    check(set(tasks) == set.union(*EXPECTED.values()), "Incomplete meeting roster")
    return result


def prepare(review: Path, out: Path) -> Row:
    """Reproduce the original comparison without replacing its earlier byte digests."""
    out.mkdir(parents=True, exist_ok=False)
    template = review / "blind/assessments.csv"
    raw = {"template": sha(template)}
    for key in "ab":
        name = f"assessments-reviewer.{key}.csv"
        src = locate(review, name, f"assessments-reviewer-{key}.csv")
        raw[f"reviewer_{key}"] = sha(src)
        normalize(src, out / name)
    source = locate(review, "adjudication-completed.csv", ADJ, "adjudication.csv")
    raw["adjudication"] = sha(source)
    normalize(source, out / ADJ)
    decisions = consensus(out / ADJ)
    prompts = by_id(template, "validation_id")
    links = read(ARCHIVE / "validation/declaration-context-mapping.csv")
    expected = [r for r in links if r["changed"] == "True" and not r["existing_label"]]
    actual = read(review / "private-mapping.csv")
    check(index(actual, *KEY) == index(expected, *KEY), "Changed query mapping")
    check({r["validation_id"] for r in expected} == prompts.keys(), "Changed blind roster")
    contexts = by_id(ARCHIVE / "validation/declaration-contexts.csv", "validation_id")
    for uid, prompt in prompts.items():
        item = contexts[uid]
        artifact = Path(item["artifact"]).relative_to(EVIDENCE)
        check(
            all(prompt[k] == item[k] for k in ("system", "revision", "sha256"))
            and prompt["contract"] == item["query"]
            and prompt["artifact"] == artifact.as_posix()
            and prompt["location"] == " | ".join(re.findall(r"L\d+-\d+", item["location"]))
            and sha(review / "blind" / artifact) == item["sha256"],
            f"Query or descriptor mismatch for {uid}",
        )
    stats = compare(
        template, out / "assessments-reviewer.a.csv", out / "assessments-reviewer.b.csv", out
    )
    original = json.loads((review / "agreement.json").read_bytes())
    earlier = original.pop("input_sha256")
    normalized = stats.pop("input_sha256")
    check(
        original == stats
        and earlier["template"] == raw["template"]
        and earlier.keys() == normalized.keys()
        and all(re.fullmatch("[0-9a-f]{64}", v) for v in earlier.values()),
        "Agreement drift",
    )
    check(
        stats["matched"] == stats["reviewer_a"][SAT] == stats["reviewer_b"][SAT] == 18
        and stats["kappa"] is None,
        "Unexpected declaration distribution",
    )
    for name in (
        COMPLETED,
        "agreement.md",
        "confusion-matrix.csv",
        "disagreements.csv",
        "reconciliation-template.csv",
    ):
        check((review / name).read_bytes() == (out / name).read_bytes(), f"Changed {name}")
    raw["assessments"] = sha(review / COMPLETED)
    normalized.update(adjudication=sha(out / ADJ), assessments=sha(out / COMPLETED))
    record = dict(raw_sha256=raw, normalized_sha256=normalized, earlier_comparison_sha256=earlier)
    document(out / "review-hashes.json", record)
    print("Consensus expectations", dict(Counter(r["target_expectation"] for r in decisions)))
    if any(raw[k] != v for k, v in earlier.items()):
        print("Earlier file digests differ. All review fields and agreement outputs reconcile.")
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch) / "normalized"
        prepare(args.review, folder)
        shutil.copytree(folder, args.output)


if __name__ == "__main__":
    main()
