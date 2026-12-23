import hashlib
import json
import subprocess
from functools import lru_cache
from pathlib import Path

from ruamel.yaml import YAML

from .models import Row, obligations

BASE = "evidence/study/completeness-v1"
SUITE = "cases/study/evaluation-v1/master-suite.yaml"
PROFILE = "cases/study/ablation-v1/expanded-v1.yaml"
INPUTS = "cases/study/completeness-v1/inputs.json"
LOCK = "cases/subjects.lock.yaml"
PARAMS = (
    "mediator",
    "source_to_mediator_relation",
    "mediator_to_target_relation",
    "forbid_direct",
    "direct_relation",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(obj: object, pretty: bool = True) -> bytes:
    return (
        json.dumps(obj, sort_keys=True, indent=2 if pretty else None, allow_nan=False) + "\n"
    ).encode()


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def freeze(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == content, f"Refusing to replace {path}")
    else:
        with path.open("xb") as out:
            out.write(content)


def query_id(q: Row) -> str:
    fields = (
        "subject_system",
        "revision",
        "descriptor_sha256",
        "companion_artifact_sha256",
        "scope_identifier",
        "contract_id",
        "contract_type",
        "source",
        "relation",
        "target",
        "applicable_parameters",
    )
    return sha(encode({k: q[k] for k in fields}))


def contract(c: Row) -> Row:
    return {
        "contract_id": c["id"],
        "contract_type": c["type"],
        "source": c.get("source"),
        "target": c.get("target"),
        "relation": c.get("relation"),
        "applicable_parameters": {k: c[k] for k in PARAMS if k in c},
    }


def eligible(q: Row, p: Row) -> bool:
    terms = obligations(q)
    return bool(terms) and all(
        t.source in p["services"]
        and (
            (t.relation == "CALLS" and t.target in p["services"])
            or (
                t.relation == "DISCOVERS_VIA"
                and p.get("registry_key")
                and t.target in p["registries"]
            )
        )
        for t in terms
    )


def yaml_file(path: Path) -> Row:
    return YAML(typ="safe").load(path)


def prepare(root: Path, profiles: Path, dest: Path) -> Row:
    pins = json.loads((root / INPUTS).read_bytes())
    index = BASE + "/bindings.json"
    require(sha((root / index).read_bytes()) == pins[index], "Unverified bindings")
    bindings = json.loads((root / index).read_bytes())
    revisions = {s["id"]: s["commit"] for s in yaml_file(root / LOCK)["subjects"]}
    expanded = yaml_file(root / PROFILE)["subjects"]
    scopes: Row = {}
    for system, spec in sorted(expanded.items()):
        p = json.loads((profiles / (system + ".json")).read_bytes())
        types = spec["scope"]["node_types"]
        p["services"] = sorted(n for n, kind in types.items() if kind == "SERVICE")
        p["registries"] = sorted(n for n, kind in types.items() if kind == "REGISTRY")
        files = spec["non_runtime"][p["parser"]]["files"]
        require(files[1:] == ([p["overlay"]] if "overlay" in p else []), "Profile drift")
        p["original_path"] = files[0]
        scopes[system] = p

    rows: list[Row] = []
    excluded: list[Row] = []
    for case_path in sorted(yaml_file(root / SUITE)["cases"]):
        case = yaml_file(root / case_path)
        system, mutation = case["system_id"], case["variant"]
        identity = {"subject_system": system, "mutation_id": mutation}
        records = [x for x in case["provenance_files"] if x.endswith("/acquisition.json")]
        if not records:
            excluded.append(dict(**identity, reason="NO_EXPANDED_ACQUISITION_PAIR"))
            continue
        require(not case["aliases"], f"Unspecified aliases for {mutation}")
        require(len(records) == 2, f"Incomplete acquisition pair {mutation}")
        p = scopes[system]
        companions: dict[str, str] = {}
        if "env" in p:
            defaults = BASE + "/" + system + "/address-defaults.json"
            raw = (root / defaults).read_bytes()
            require(sha(raw) == pins[defaults], "Unverified defaults metadata")
            companions["subjects/" + system + "/" + p["env"]] = json.loads(raw)[
                "upstream_env_sha256"
            ]
        if "overlay" in p:
            overlay = BASE + "/" + system + "/" + p["overlay"]
            companions[overlay] = pins[overlay]

        document = case["contract_document"]
        spec = yaml_file(root / document)
        require(spec["system_id"] == system, "Contract subject mismatch")
        queries: list[Row] = []
        for c in spec["contracts"]:
            q = contract(c)
            if eligible(q, p):
                queries.append(q)
            else:
                excluded.append(
                    dict(**identity, contract_id=c["id"], reason="OUTSIDE_LANGUAGE_" + c["type"])
                )

        seen = set()
        for path in sorted(records):
            require(path in bindings, f"Unbound acquisition {path}")
            raw_record = json.loads((root / path).read_bytes())
            info = {
                k: raw_record[k]
                for k in (
                    "system_id",
                    "variant",
                    "commit",
                    "descriptor",
                    "descriptor_sha256",
                    "patch_sha256",
                )
            }
            variant = info["variant"]
            require(
                info["system_id"] == system
                and info["commit"] == revisions[system]
                and variant in {"baseline", mutation}
                and variant not in seen
                and info["descriptor"] == p["original_path"],
                f"Wrong acquisition {path}",
            )
            seen.add(variant)
            descriptor = BASE + "/" + bindings[path]
            require(pins[descriptor] == info["descriptor_sha256"], f"Hash conflict {path}")
            role = "baseline" if variant == "baseline" else "mutant"
            patch = f"mutations/patches/{system}/{variant}.patch" if role == "mutant" else None
            for q in queries:
                row = dict(
                    **identity,
                    **q,
                    assessment_id=f"{mutation}/{role}/{q['contract_id']}",
                    role=role,
                    revision=info["commit"],
                    descriptor_path=descriptor,
                    descriptor_sha256=pins[descriptor],
                    companion_artifact_paths=sorted(companions),
                    companion_artifact_sha256=companions,
                    declaration_profile=p["id"],
                    scope_identifier=system + "/" + p["id"] + "/" + sha(encode(p)),
                    acquisition_path=path,
                    patch_path=patch,
                    patch_sha256=info["patch_sha256"],
                    contract_path=document,
                    contract_sha256=sha((root / document).read_bytes()),
                )
                row["query_id"] = query_id(row)
                rows.append(row)
    rows.sort(key=lambda r: r["assessment_id"])
    require(
        bool(rows) and len({r["assessment_id"] for r in rows}) == len(rows),
        "Empty or duplicate population",
    )
    manifest = {"schema": 1, "profiles": scopes, "assessments": rows, "exclusions": excluded}
    payload = encode(manifest)
    freeze(dest, payload)
    freeze(dest.with_suffix(".sha256"), (sha(payload) + "\n").encode())
    return manifest


def load(path: Path) -> Row:
    raw = path.read_bytes()
    require(sha(raw) == path.with_suffix(".sha256").read_text().strip(), "Manifest hash mismatch")
    data = json.loads(raw)
    seen = set()
    for q in data["assessments"]:
        p = data["profiles"][q["subject_system"]]
        require(
            q["query_id"] == query_id(q)
            and q["assessment_id"] not in seen
            and q["scope_identifier"] == "/".join((q["subject_system"], p["id"], sha(encode(p))))
            and q["declaration_profile"] == p["id"]
            and sorted(q["companion_artifact_sha256"]) == q["companion_artifact_paths"],
            "Invalid query or duplicate identity",
        )
        seen.add(q["assessment_id"])
    require(bool(seen), "Empty manifest")
    return data


@lru_cache(maxsize=8)
def blob(repo: Path, revision: str, path: str) -> bytes:
    try:
        return subprocess.run(
            ["git", "-C", str(repo), "show", revision + ":" + path], check=True, capture_output=True
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise FileNotFoundError(path) from exc


def artifacts(q: Row, root: Path, subjects: Path) -> tuple[dict[str, bytes], list[str]]:
    files: dict[str, bytes] = {}
    errors = []
    for name, expected in {
        q["descriptor_path"]: q["descriptor_sha256"],
        **q["companion_artifact_sha256"],
    }.items():
        try:
            if name.startswith("subjects/"):
                _, system, member = name.split("/", 2)
                data = blob(subjects / system, q["revision"], member)
            else:
                data = (root / name).read_bytes()
        except OSError:
            errors.append("MISSING_ARTIFACT " + name)
            continue
        if sha(data) != expected:
            errors.append("HASH_MISMATCH " + name + " observed=" + sha(data))
        else:
            files[name] = data
    return files, errors
