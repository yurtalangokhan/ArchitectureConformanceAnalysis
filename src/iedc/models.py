from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

type Row = dict[str, Any]


class State(StrEnum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    INDETERMINATE = "INDETERMINATE"


class Verdict(StrEnum):
    SATISFIED = "SATISFIED"
    VIOLATED = "VIOLATED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Term:
    source: str
    relation: str
    target: str
    forbidden: bool = False


@dataclass
class Inspection:
    slots: list[str] = field(default_factory=list)
    matches: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)

    @property
    def state(self) -> State:
        if self.matches:
            return State.PRESENT
        return State.INDETERMINATE if self.issues else State.ABSENT

    @property
    def reason(self) -> str:
        if self.matches:
            return "EXPLICIT_DECLARATION_FOUND"
        return self.issues[0].split(" ", 1)[0] if self.issues else "EXHAUSTIVE_SEARCH_NO_MATCH"


def obligations(q: Row) -> list[Term]:
    kind = q["contract_type"]
    s, t = q["source"], q["target"]
    if kind in {"FORBIDDEN_RELATION", "REQUIRED_RELATION"}:
        return [Term(s, q["relation"], t, kind == "FORBIDDEN_RELATION")]
    if kind == "MEDIATION":
        p = q["applicable_parameters"]
        m = p["mediator"]
        terms = [
            Term(s, p["source_to_mediator_relation"], m),
            Term(m, p["mediator_to_target_relation"], t),
        ]
        if p["forbid_direct"]:
            terms.append(Term(s, p["direct_relation"], t, True))
        return terms
    return []
