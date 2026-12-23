from dataclasses import asdict

from . import aspire_checker, compose_checker
from .models import Inspection, Row, State, Term, Verdict, obligations


def decide(term: Term, report: Inspection) -> Verdict:
    if report.state == State.INDETERMINATE:
        return Verdict.UNKNOWN
    present = report.state == State.PRESENT
    return Verdict.VIOLATED if present == term.forbidden else Verdict.SATISFIED


def evaluate(q: Row, profile: Row, files: dict[str, bytes], errors: list[str]) -> Row:
    terms = obligations(q)
    check = {"compose": compose_checker.inspect, "aspire": aspire_checker.inspect}.get(
        profile["parser"]
    )
    details = []
    for term in terms:
        if errors:
            report = Inspection(issues=errors)
        elif check is None:
            report = Inspection(issues=["UNSUPPORTED_SYNTAX unknown profile"])
        else:
            report = check(term, profile, files, q["descriptor_path"])
        details.append(
            dict(
                **asdict(term),
                **asdict(report),
                state=report.state,
                verdict=decide(term, report),
                reason=report.reason,
            )
        )
    if not details:
        details.append(
            {
                "slots": [],
                "matches": [],
                "issues": ["UNSUPPORTED_CONTRACT " + q["contract_type"]],
                "state": State.INDETERMINATE,
                "verdict": Verdict.UNKNOWN,
                "reason": "UNSUPPORTED_CONTRACT",
            }
        )

    # Strong Kleene conjunction. A violation decides even if another leg is open.
    order = [Verdict.VIOLATED, Verdict.UNKNOWN, Verdict.SATISFIED]
    decisive = min(details, key=lambda item: order.index(item["verdict"]))
    verdict = decisive["verdict"]
    state = decisive["state"]
    reason = decisive["reason"]
    if len(terms) > 1 and verdict == Verdict.SATISFIED:
        # For a compound, PRESENT denotes the complete pattern including the prohibition.
        state, reason = State.PRESENT, "ALL_OBLIGATIONS_MET"
    issues = sorted({i for item in details for i in item["issues"]})
    matches = [m for item in details for m in item["matches"]]
    status = (
        "INPUT_FAILURE"
        if errors
        else "UNSUPPORTED"
        if not terms or check is None
        else "INCOMPLETE"
        if issues
        else "COMPLETE"
    )
    return {
        "verdict": verdict,
        "inspection_state": state,
        "reason_code": reason,
        "status": status,
        "inspected_artifacts": sorted(files),
        "obligations": details,
        "inspected_declaration_slots": sorted({s for item in details for s in item["slots"]}),
        "matching_declarations": matches,
        "source_locations": [m.split(" ")[0] for m in matches],
        "unresolved_items": issues,
    }
