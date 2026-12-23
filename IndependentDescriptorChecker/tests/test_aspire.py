import pytest

from iedc.aspire_checker import inspect
from iedc.models import Inspection, State, Term

A = 'var first = app.AddProject<Projects.Left>("a")'
B = 'var second = app.AddProject<Projects.Right>("b");'
REF = ".WithReference(second)"


def check(code: str) -> Inspection:
    return inspect(Term("a", "CALLS", "b"), {}, {"p.cs": code.encode()}, "p.cs")


def test_removal_rename_comments_and_irrelevant_declarations() -> None:
    code = B + "\n" + A + REF + ";"
    assert check(code).state == State.PRESENT
    assert check(code).matches[0].startswith("p.cs:2:")
    assert check("// ok\n" + code.replace("second", "other")).state == State.PRESENT
    assert check(code.replace(REF, "")).state == State.ABSENT
    extra = 'app.AddProject<Projects.Extra>("extra");'
    assert check(extra + code).state == check(code + extra).state == State.PRESENT


@pytest.mark.parametrize(
    "suffix",
    [
        '.WithEnvironment("B", second)',
        ".WaitFor(second)",
        ".Configure(x => x.WithReference(second))",
        ".UseHelper(second)",
        "",
    ],
)
def test_outside(suffix: str) -> None:
    assert check(B + A + suffix + ";").state == State.ABSENT


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        (B + A + "; if (on) first" + REF + ";", "UNSUPPORTED_SYNTAX"),
        (B + "if (on) { " + A + REF + "; }", "UNSUPPORTED_SYNTAX"),
        (B + A + ".WithReference(missing);", "UNRESOLVED_VARIABLE"),
        (B + A + ".WithReference(Resolve());", "UNSUPPORTED_SYNTAX"),
        (B + A + ".WithReference(;", "PARSE_ERROR"),
        (B + B + A + REF + ";", "AMBIGUOUS_TARGET"),
        (B + "second = find();" + A + REF + ";", "AMBIGUOUS_TARGET"),
    ],
)
def test_incomplete(code: str, reason: str) -> None:
    result = check(code)
    assert result.state == State.INDETERMINATE
    assert result.reason == reason


def test_infrastructure_and_decisive_witness() -> None:
    infra = 'var cache = app.AddRedis("cache");'
    assert check(infra + B + A + ".WithReference(cache);").state == State.ABSENT
    assert check(B + A + ".WithReference(unknown)" + REF + ";").state == State.PRESENT
