"""Prepare an outcome-blind review directory or aggregate two independent submissions."""

import argparse
import csv
import json
import shutil
from collections import Counter
from pathlib import Path

from completeness_evaluation import read
from completeness_pins import PRIOR, REPORT, ROOT

from archdrift.experiments.evaluation import Row
from archdrift.experiments.evaluation_replay import table

TEMPLATE = "ground-truth-review-template.csv"
GUIDE = "reviewer-guidelines.md"
OPTIONS = ("accept", "revise", "reject")


def prepare(out: Path) -> None:
    # Only author-proposed design fields may be disclosed in the blind packet.
    specs = read(ROOT / PRIOR / "mutation-catalog.csv")
    plans = {r["mutation"]: r for r in read(ROOT / PRIOR / "ground-truth-review.csv")}
    blank = []
    for r in specs:
        plan = plans[r["mutation"]]
        expected = "absent" if r["additions"] else "present"
        after = "present" if r["additions"] else "absent"
        blank.append(
            dict(
                mutation=r["mutation"],
                system=r["system"],
                revision=r["pin"],
                intended_change=r["description"],
                patch=r["patch"],
                reference=r["reference"],
                contracts=r["contracts"],
                baseline_expectation=f"Target compliant, edited edges {expected}",
                mutant_expectation=f"Target violations, edited edges {after}",
                expected_additions=r["additions"],
                expected_removals=r["removals"],
                targets=r["violations"],
                proposed_intent=plan["intent"],
                verification=plan["planned_check"]
                or "Inspect the caller, binding and patch. Record gates and ambiguous endpoints.",
                reviewer_decision="",
                reviewer_confidence="",
                reviewer_comments="",
            )
        )
    table(out / TEMPLATE, blank)
    (out / GUIDE).write_text(
        """# Independent architecture review

Use one unmarked copy per expert. Work independently before discussing disagreements.
Review only the proposed design, the supplied reference models, policies, patches and
the pinned upstream versions. No system execution is required. Keep submissions private.

1. Locate each caller and target at the specified revision. Inspect the patch, including
   activation requirements, aliases, indirect access and incidental changes.
2. Check the proposed baseline and mutant expectations against every listed contract.
   Check direction, service identity and relation type. A missing observation cannot prove removal.
3. Assess whether the proposed intent is defensible. DECLARED concerns explicit configuration,
   POTENTIAL concerns possible code interactions, OBSERVED requires execution evidence and
   STRUCTURAL concerns the reference model. Record uncertainty when the packet is insufficient.
4. Enter accept, revise or reject in reviewer_decision. Accept only if all proposed claims
   hold. Use revise for correctable ambiguities and reject for incompatible claims.
   Give low, medium or high confidence and place any rationale or dissent in reviewer_comments.
   Leave the decision blank when unassessed. Preserve IDs and all design columns.
5. Return a UTF-8 CSV to the coordinator. Do not include names, credentials or unpublished data
   in comments. Report overlap with the study authors or prior exposure to outcomes separately.

The design fields are author proposals. They can anchor judgement. Record alternatives even
when the proposed label seems plausible. Preserve original responses before adjudication.
""",
        encoding="utf-8",
        newline="\n",
    )
    (out / "ground-truth-review-status.md").write_text(
        f"""# Independent review pending

The [blank template]({TEMPLATE}) contains {len(blank)} proposals. No responses or independent
validation are claimed. Percentage agreement and Cohen's kappa are unavailable.

Recruit at least two independent architecture experts. Give each a separate copy of only the
directory produced by the first command. Keep the publication results out of the packet.

~~~powershell
python tools/completeness_review.py --packet workspaces/blind-review
python tools/completeness_review.py --compare workspaces/reviewer-a.csv workspaces/reviewer-b.csv
~~~

Pair by mutation ID. Report nominal, unweighted agreement over complete pairs. A missing row
or blank decision is missing, never a disagreement. No pairs means both metrics are undefined.
Unit expected agreement makes kappa undefined. With more reviewers report each pair separately.
Preserve disagreements and confidence levels for adjudication. No test of independence is implied.
""",
        encoding="utf-8",
        newline="\n",
    )


def packet(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    for name in (TEMPLATE, GUIDE):
        shutil.copyfile(ROOT / REPORT / name, out / name)
    for r in read(ROOT / REPORT / TEMPLATE):
        for key, allowed in (
            ("patch", "mutations/patches/"),
            ("reference", "graphs/baseline/"),
            ("contracts", "contracts/"),
        ):
            path = r[key]
            if not path.startswith(
                (allowed, "cases/study/ablation-v1/", "cases/study/acquisition-v2/")
            ) or (
                Path(path).name not in ("baseline.yaml", "contracts.yaml")
                and not path.startswith(allowed)
            ):
                raise ValueError("Outside review allowlist")
            if ".." in Path(path).parts:
                raise ValueError(path)
            (out / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, out / path)


def submissions(path: Path, ids: set[str]) -> dict[str, str]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        data = csv.DictReader(f)
        if not {
            "mutation",
            "reviewer_decision",
            "reviewer_confidence",
            "reviewer_comments",
        }.issubset(data.fieldnames or []):
            raise ValueError("Invalid reviewer header")
        seen = set()
        responses = {}
        for r in data:
            mid = r["mutation"]
            decision = r["reviewer_decision"].strip().lower()
            confidence = r["reviewer_confidence"].strip().lower()
            if mid not in ids or mid in seen:
                raise ValueError("Unknown or repeated mutation")
            seen.add(mid)
            if decision:
                if decision not in OPTIONS or confidence not in ("low", "medium", "high"):
                    raise ValueError("Invalid decision or confidence")
                responses[mid] = decision
    return responses


def agreement(a: dict[str, str], b: dict[str, str], ids: set[str]) -> Row:
    common = sorted(a.keys() & b.keys())
    n = len(common)
    matches = sum(a[k] == b[k] for k in common)
    x, y = (Counter(values[k] for k in common) for values in (a, b))
    exp = sum(x[k] * y[k] for k in OPTIONS)
    return dict(
        eligible=len(ids),
        matched=n,
        missing_a=sorted(ids - a.keys()),
        missing_b=sorted(ids - b.keys()),
        matches=matches,
        disagreements=[k for k in common if a[k] != b[k]],
        percent_agreement=100 * matches / n if n else None,
        kappa=(n * matches - exp) / (n * n - exp) if n * n != exp else None,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--packet", type=Path)
    mode.add_argument("--compare", type=Path, nargs=2)
    args = parser.parse_args()
    if args.packet:
        packet(args.packet)
    else:
        left, right = args.compare
        if left.samefile(right):
            parser.error("Supply two independent files")
        ids = {r["mutation"] for r in read(ROOT / REPORT / TEMPLATE)}
        print(json.dumps(agreement(submissions(left, ids), submissions(right, ids), ids), indent=2))
