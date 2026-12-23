from pathlib import Path

import pytest

from iedc.execution import run, verified
from iedc.manifest import encode, freeze, load, query_id, sha
from iedc.models import Row


def fixture(root: Path) -> Path:
    profile = {"id": "example", "services": ["x", "y"], "parser": "compose", "aliases": {}}
    descriptor = b"services: {x: {environment: [Y_ADDR=y]}, y: {}}"
    freeze(root / "compose.yml", descriptor)
    q: Row = {
        "descriptor_path": "compose.yml",
        "descriptor_sha256": sha(descriptor),
        "subject_system": "demo",
        "revision": "pinned",
        "mutation_id": "case",
        "declaration_profile": "example",
        "acquisition_path": "snapshot",
        "scope_identifier": "demo/example/" + sha(encode(profile)),
        "contract_id": "spec",
        "contract_type": "REQUIRED_RELATION",
        "contract_path": "spec.yml",
        "contract_sha256": sha(b"spec"),
        "applicable_parameters": {},
        "source": "x",
        "target": "y",
        "relation": "CALLS",
        "companion_artifact_paths": [],
        "companion_artifact_sha256": {},
    }
    q["query_id"] = query_id(q)
    rows = [dict(q, role=r, assessment_id=f"case/{r}/spec") for r in ("baseline", "mutant")]
    data = encode({"assessments": rows, "exclusions": [], "profiles": {"demo": profile}})
    path = root / "input.json"
    freeze(path, data)
    freeze(path.with_suffix(".sha256"), (sha(data) + "\n").encode())
    return path


def test_semantic_identity_and_integrity(tmp_path: Path) -> None:
    path = fixture(tmp_path)
    a, b = load(path)["assessments"]
    assert query_id(a) == query_id(b) != query_id(dict(b, target="different"))
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Manifest hash"):
        load(path)


def test_replay_and_tamper(tmp_path: Path) -> None:
    path = fixture(tmp_path)
    out = tmp_path / "results"
    for _ in range(2):
        summary = run(path, out, tmp_path, tmp_path)
        assert summary["queries"] == 1 and summary["assessments"] == 2
        assert len(verified(path, out)) == 2
    (out / "independent-verdicts.jsonl").write_bytes(b"")
    with pytest.raises(ValueError, match="result hash"):
        verified(path, out)


def test_failed_inputs_are_preserved(tmp_path: Path) -> None:
    path = fixture(tmp_path)
    out = tmp_path / "results"
    (tmp_path / "compose.yml").write_bytes(b"")
    run(path, out, tmp_path, tmp_path)
    rows = verified(path, out)
    assert len(rows) == 2
    assert all(r["status"] == "INPUT_FAILURE" and r["reason_code"] == "HASH_MISMATCH" for r in rows)
