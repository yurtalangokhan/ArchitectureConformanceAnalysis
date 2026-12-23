import csv
import io
import json
import platform
import subprocess
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from .evaluator import evaluate
from .manifest import artifacts, encode, freeze, load, require, sha
from .models import Row, Verdict

FILES = (
    "independent-verdicts.jsonl",
    "independent-summary.json",
    "execution-manifest.json",
    "exclusions.csv",
)
KEYS = (
    "assessment_id",
    "query_id",
    "subject_system",
    "mutation_id",
    "role",
    "revision",
    "contract_id",
    "scope_identifier",
    "descriptor_sha256",
    "declaration_profile",
)


def csv_bytes(rows: list[Row], fields: list[str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fields, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def count(rows: list[Row], key: str) -> Row:
    values = Counter(r[key] for r in rows)
    return {v.value: values[v] for v in Verdict}


def population(data: Row) -> Row:
    rows = data["assessments"]
    return {
        "assessments": len(rows),
        "queries": len({r["query_id"] for r in rows}),
        "acquisitions": len({r["acquisition_path"] for r in rows}),
        "primary_hashes": len({r["descriptor_sha256"] for r in rows}),
    }


def provenance(path: Path, data: Row) -> Row:
    package = Path(__file__).resolve().parent
    sources = sorted(p for p in package.glob("*.py") if p.name != "comparison.py")
    try:
        revision = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", *[p.name for p in sources]],
            cwd=package,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
    except OSError:
        revision = ""
    return {
        "manifest_sha256": sha(path.read_bytes()),
        "checker_git_revision": revision or None,
        "checker_files": {p.name: sha(p.read_bytes()) for p in sources},
        "python": platform.python_version(),
        "dependencies": {
            k: version(k) for k in ("iedc", "ruamel.yaml", "tree-sitter", "tree-sitter-c-sharp")
        },
        "configuration": {
            "mode": "offline",
            "profiles": data["profiles"],
            "ordering": "assessment_id",
        },
        "inputs": {
            k: v
            for q in data["assessments"]
            for k, v in {
                q["descriptor_path"]: q["descriptor_sha256"],
                q["contract_path"]: q["contract_sha256"],
                **q["companion_artifact_sha256"],
            }.items()
        },
    }


def run(path: Path, out: Path, root: Path, subjects: Path) -> Row:
    data = load(path)
    rows: list[Row] = []
    exclusions = list(data["exclusions"])
    for q in data["assessments"]:
        files, errors = artifacts(q, root, subjects)
        decision = evaluate(q, data["profiles"][q["subject_system"]], files, errors)
        row = {k: q[k] for k in KEYS}
        row.update(decision, checker_version=version("iedc"))
        rows.append(row)
        if row["status"] != "COMPLETE":
            exclusions.append(
                dict(**{k: row[k] for k in KEYS}, reason=" | ".join(row["unresolved_items"]))
            )
    distinct = {r["query_id"]: r for r in rows}
    require(
        all(r["verdict"] == distinct[r["query_id"]]["verdict"] for r in rows),
        "Inconsistent results for repeated query",
    )
    summary = dict(
        **population(data),
        verdicts=count(rows, "verdict"),
        distinct_verdicts=count(list(distinct.values()), "verdict"),
        status=dict(Counter(r["status"] for r in rows)),
        by_subject={
            s: count([r for r in rows if r["subject_system"] == s], "verdict")
            for s in data["profiles"]
        },
        by_role={
            role: count([r for r in rows if r["role"] == role], "verdict")
            for role in ("baseline", "mutant")
        },
    )
    contents = [
        b"".join(encode(row, False) for row in rows),
        encode(summary),
        encode(provenance(path, data)),
        csv_bytes(
            exclusions,
            ["subject_system", "mutation_id", "role", "contract_id", "assessment_id", "reason"],
        ),
    ]
    for name, body in zip(FILES, contents, strict=True):
        freeze(out / name, body)
    freeze(out / "independent-results.sha256", hashes(out))
    return summary


def hashes(out: Path) -> bytes:
    return "".join(f"{sha((out / name).read_bytes())}  {name}\n" for name in FILES).encode()


def verified(path: Path, out: Path) -> list[Row]:
    require(
        (out / "independent-results.sha256").read_bytes() == hashes(out),
        "Independent result hash mismatch",
    )
    execution = json.loads((out / "execution-manifest.json").read_bytes())
    require(sha(path.read_bytes()) == execution["manifest_sha256"], "Different manifest")
    rows = [json.loads(line) for line in (out / FILES[0]).read_bytes().splitlines()]
    queries = load(path)["assessments"]
    require(
        len(rows) == len(queries)
        and all(all(r[k] == q[k] for k in KEYS) for r, q in zip(rows, queries, strict=True)),
        "Result population mismatch",
    )
    return rows
