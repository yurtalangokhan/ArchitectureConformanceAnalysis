from pathlib import Path

import pytest

from iedc.evaluator import evaluate
from iedc.manifest import artifacts, freeze, sha
from iedc.models import Row

PROFILE: Row = {"parser": "compose", "services": ["a", "b", "m"], "aliases": {}}
QUERY: Row = {"source": "a", "relation": "CALLS", "target": "b", "descriptor_path": "d"}


@pytest.mark.parametrize(
    ("kind", "present", "absent"),
    [
        ("REQUIRED_RELATION", "SATISFIED", "VIOLATED"),
        ("FORBIDDEN_RELATION", "VIOLATED", "SATISFIED"),
    ],
)
def test_polarity_and_removal(kind: str, present: str, absent: str) -> None:
    q = dict(QUERY, contract_type=kind)
    for env, verdict in (("[B_ADDR=b]", present), ("[]", absent), ("[B_ADDR]", "UNKNOWN")):
        descriptor = "services: {a: {environment: " + env + "}, b: {}}"
        assert evaluate(q, PROFILE, {"d": descriptor.encode()}, [])["verdict"] == verdict


@pytest.mark.parametrize(
    ("first", "second", "verdict"),
    [
        ("M_ADDR=m", "B_ADDR=b", "SATISFIED"),
        ("", "B_ADDR=b", "VIOLATED"),
        ("M_ADDR=m", "", "VIOLATED"),
        ("M_ADDR=m, B_ADDR=b", "B_ADDR", "VIOLATED"),
        ("M_ADDR=m", "B_ADDR", "UNKNOWN"),
    ],
)
def test_mediation(first: str, second: str, verdict: str) -> None:
    q = dict(
        QUERY,
        contract_type="MEDIATION",
        applicable_parameters={
            "mediator": "m",
            "source_to_mediator_relation": "CALLS",
            "mediator_to_target_relation": "CALLS",
            "direct_relation": "CALLS",
            "forbid_direct": True,
        },
    )
    raw = (
        f"services:\n  a:\n    environment: [{first}]\n  m:\n    environment: [{second}]\n  b: {{}}"
    )
    result = evaluate(q, PROFILE, {"d": raw.encode()}, [])
    assert result["verdict"] == verdict and len(result["obligations"]) == 3


def test_integrity(tmp_path: Path) -> None:
    q = dict(
        QUERY,
        contract_type="REQUIRED_RELATION",
        descriptor_sha256=sha(b"original"),
        companion_artifact_sha256={"missing": sha(b"x")},
    )
    freeze(tmp_path / "d", b"changed")
    files, errors = artifacts(q, tmp_path, tmp_path)
    assert len(errors) == 2 and errors[0].startswith("HASH_MISMATCH")
    result = evaluate(q, PROFILE, files, errors)
    assert result["verdict"] == "UNKNOWN" and result["status"] == "INPUT_FAILURE"
    with pytest.raises(ValueError, match="Refusing"):
        freeze(tmp_path / "d", b"replacement")


def test_unsupported() -> None:
    result = evaluate(dict(QUERY, contract_type="OTHER"), PROFILE, {}, [])
    assert result["verdict"] == "UNKNOWN" and result["status"] == "UNSUPPORTED"
