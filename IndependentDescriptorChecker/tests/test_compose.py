import pytest

from iedc.compose_checker import inspect
from iedc.models import Inspection, Row, State, Term

PROFILE: Row = {
    "services": ["a", "b", "c"],
    "registries": ["reg"],
    "aliases": {},
    "registry_key": "REGISTRY_HOST",
}
TERM = Term("a", "CALLS", "b")


def check(env: str, profile: Row = PROFILE, term: Term = TERM, **files: bytes) -> Inspection:
    source = "services:\n  a:\n    environment: " + env + "\n  b: {}\n  c: {}\n"
    return inspect(term, profile, {"main": source.encode(), **files}, "main")


@pytest.mark.parametrize("env", ["[B_ADDR=b:30]", "{B_ADDR: 'http://b:30'}", "[B_ADDR=b]"])
def test_mapping_and_list(env: str) -> None:
    result = check(env)
    assert result.state == State.PRESENT
    assert result.matches[0].startswith("main:3 ")


def test_defaults() -> None:
    result = check(
        "[B_ADDR]",
        dict(PROFILE, env="defaults"),
        defaults=b"B_ADDR=http://${NAME}:${PORT}\nPORT=42\nNAME=b",
    )
    assert result.state == State.PRESENT
    assert "defaults:2 PORT" in result.slots


@pytest.mark.parametrize(
    ("env", "code"),
    [
        ("[B_ADDR]", "UNRESOLVED_VARIABLE"),
        ("{B_ADDR: '${X}'}", "UNRESOLVED_VARIABLE"),
        ("{B_ADDR: b, B_ADDR: c}", "DUPLICATE_KEY"),
        ("[B_ADDR=c, B_ADDR=b]", "CONFLICTING_BINDINGS"),
        ("[B_ADDR=not-known]", "UNRESOLVED_TARGET"),
        ("{B_ADDR: ['b']}", "UNSUPPORTED_SYNTAX"),
        ("{B_ADDR: 'b:no'}", "UNSUPPORTED_SYNTAX"),
        ("[B_ADDR=b", "PARSE_ERROR"),
        ("{<<: {B_ADDR: b}}", "UNSUPPORTED_SYNTAX"),
    ],
)
def test_open_slots(env: str, code: str) -> None:
    report = check(env)
    assert report.state == State.INDETERMINATE
    assert report.reason == code


def test_overlay() -> None:
    profile = dict(PROFILE, overlay="more")
    assert check("[]", profile).reason == "MISSING_ARTIFACT"
    more = b"services: {a: {environment: [B_ADDR=c]}}"
    assert check("[B_ADDR=b]", profile, more=more).reason == "CONFLICTING_BINDINGS"
    assert check("[]", profile, more=more.replace(b"=c", b"=b")).state == State.PRESENT


def test_identity_ambiguity_cannot_close_query() -> None:
    ambiguous = dict(PROFILE, aliases={"b": ["host"], "c": ["host"]})
    assert check("[C_ADDR=c]").state == State.ABSENT
    assert check("[C_ADDR=host]", ambiguous).reason == "AMBIGUOUS_TARGET"
    assert check("[C_ADDR=host, B_ADDR=b]", ambiguous).state == State.PRESENT


def test_registry_only() -> None:
    env = "{REGISTRY_HOST: reg, DB_HOST: b}"
    assert check(env).state == State.ABSENT
    assert check(env, term=Term("a", "DISCOVERS_VIA", "reg")).state == State.PRESENT


def test_irrelevant_edits_and_empty_scope() -> None:
    for source in (
        b"services: {a: {}, b: {}}",
        b"# comment\nservices: {c: {}, b: {}, a: {depends_on: [b], ports: ['1:1']}}",
    ):
        result = inspect(TERM, PROFILE, {"x": source}, "x")
        assert result.state == State.ABSENT and result.slots
    assert check("[IGNORED=x, B_ADDR=b]").state == check("[B_ADDR=b, IGNORED=x]").state
