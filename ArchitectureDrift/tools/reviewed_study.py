"""Build or verify the reviewed supplement without changing the frozen replay tools."""

import argparse
import hashlib
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from completeness_evaluation import METHODS, read
from completeness_pins import ROOT
from declaration_agreement import COMPLETED, LABELS, UNRESOLVED
from report_evaluation import write
from review_inputs import ADJ, EXPECTED, consensus, prepare
from run_evaluation import hashes
from supplementary_analysis import ARCHIVE, inputs, verify
from supplementary_artifacts import check
from supplementary_audit import ablations
from supplementary_comparison import PRIMARY, ledger, score, sensitivity
from supplementary_validation import HUMAN, KEY, SAT, VIOL, C, E, H, Index, by_id, catalog, index

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import FULL, Row, fingerprint
from archdrift.experiments.evaluation_replay import document, table

RELEASE = ARCHIVE.with_name("supplementary-reviewed-v1")
SCORES = "reference-label-sensitivity.csv"


def load(path: Path) -> Row:
    value: Row = json.loads(path.read_bytes())
    return value


def accepted_designs(specs: dict[str, Row]) -> set[str]:
    a, b = (by_id(H / f"reviewer-{key}.csv") for key in "ab")
    check(a.keys() == b.keys() == specs.keys(), "Design roster mismatch")
    return {m for m in specs if a[m]["reviewer_decision"] == b[m]["reviewer_decision"] == "accept"}


def structural_scores(specs: dict[str, Row], pairs: Index, selected: set[str]) -> list[Row]:
    """Use the original paired detection rule and micro-score only selected mutant checks."""
    views = ablations(specs)
    results = []
    for system in ["all", *sorted({s["system"] for s in specs.values()})]:
        ids = sorted(m for m in selected if system == "all" or specs[m]["system"] == system)
        for method in METHODS:
            rows: list[Row] = []
            hits = 0
            for m in ids:
                targets = specs[m]["violations"].split("|")
                detected = int(views[m, FULL]["structural_fn"]) == 0 and all(
                    pairs[FULL, m, "mutant", c][method]["verdict"] == VIOL
                    and pairs[FULL, m, "baseline", c][method]["verdict"] != VIOL
                    for c in targets
                )
                hits += int(detected)
                rows.extend(
                    pairs[FULL, m, "mutant", c][method] for c in sorted(specs[m]["policies"])
                )
            verdicts = Counter(r["verdict"] for r in rows)
            results.append(
                dict(
                    system=system,
                    method=method,
                    mutations=len(ids),
                    detected=hits,
                    satisfied=verdicts[SAT],
                    violated=verdicts[VIOL],
                    **score(rows),
                )
            )
    return results


def differences(scenarios: Row, restricted: list[Row]) -> list[Row]:
    rows = []
    for method in PRIMARY:
        base = scenarios["A_reference/" + method]
        alternatives = [r for r in scenarios.values() if r["method"] == method and r != base]
        [subset] = [r for r in restricted if r["method"] == method and r["system"] == "all"]
        for values in [*alternatives, dict(subset, scenario="initial_joint_acceptance")]:
            row = dict(scenario=values["scenario"], method=method, total=values["total"])
            for key in (
                "definitive",
                "true_positive",
                "incorrect_satisfactions",
                "false_positive",
                "decision_coverage",
                "contract_precision",
                "contract_recall",
                "contract_f1",
            ):
                row["delta_" + key] = values[key] - base[key] if key in values else None
            rows.append(row)
    return rows


def rescore(out: Path, actions: list[Row], summary: Row) -> None:
    specs = catalog()
    systems = Counter(s["system"] for s in specs.values())
    check(systems == {"astronomy-shop": 11, "eshop": 11, "teastore": 11}, "Population drift")
    accepted = accepted_designs(specs)
    tasks = by_id(ARCHIVE / "validation/adjudication-preparation.csv")
    check(
        {k[0] for k in index(actions, "mutation")} == specs.keys() - accepted == tasks.keys(),
        "Unexpected adjudication roster",
    )
    changes = {}
    for r in actions:
        mid, value = r["mutation"], r["target_expectation"]
        check(
            mid in EXPECTED[value]
            and r["final_decision"] == "revise"
            and r["contract"] == tasks[mid]["targets"] == specs[mid]["violations"]
            and r["proposed_intent"] == tasks[mid]["proposed_intent"],
            f"Scope drift for {mid}",
        )
        if value != "unchanged":
            changes[mid] = value
    links = index(read(ARCHIVE / "validation/declaration-context-mapping.csv"), *KEY)
    pairs = ledger(specs, links)
    original = load(ARCHIVE / "summary.json")
    for key in original.keys() - {"expert", "declarations", "scores"}:
        check(summary[key] == original[key], f"Unexpected change in {key}")
    with tempfile.TemporaryDirectory() as scratch:
        result = sensitivity(Path(scratch), pairs, changes)
        check(result == summary["scores"], "Sensitivity replay differs")
        check(all(result[k] == v for k, v in original["scores"].items()), "Primary score drift")
        shutil.copyfile(Path(scratch) / SCORES, out / SCORES)
    reference = {
        (r["group"], r["method"]): r
        for r in read(C / "witness-only-comparison.csv")
        if r["view"] == FULL and r["role"] == "mutant" and r["stratum"] in {"all", "system"}
    }
    full = structural_scores(specs, pairs, set(specs))
    for row in full:
        archived = reference[row["system"], row["method"]]
        check(
            all(str(v) == archived[k] for k, v in row.items() if k in archived),
            "Structural scores differ from completeness-v1",
        )
    table(out / "primary.csv", full)
    restricted = structural_scores(specs, pairs, accepted)
    table(out / "accepted-designs.csv", restricted)
    table(out / "differences.csv", differences(result, restricted))


def check_reviews(summary: Row, actions: list[Row], stats: Row) -> None:
    d, h = summary["expert"], summary["declarations"]
    prior = load(ARCHIVE / "summary.json")
    check(
        all(d[k] == prior["expert"][k] for k in ("jointly_accepted", "joint_revisions"))
        and all(
            h[k] == prior["declarations"][k]
            for k in (
                "assessments",
                "contexts",
                "previously_unlabelled",
                "review_contexts",
                "roles",
            )
        ),
        "Historical populations changed",
    )
    initial = load(H / "reviewer-agreement.json")
    check(all(d[k] == v for k, v in initial.items()), "Initial design votes changed")
    check(
        d["adjudicated"] == d["action_cases"] == len(actions)
        and not d["pending"]
        and d["final_accepted"] is None
        and d["acceptances_after_adjudication"] == 0
        and d["changed_expectations"]
        == sorted(r["mutation"] for r in actions if r["target_expectation"] != "unchanged")
        and d["adjudication_counts"] == Counter(r["final_decision"] for r in actions)
        and sorted(d["further_revisions"]) == sorted(r["mutation"] for r in actions),
        "Incomplete consensus or unexpected acceptance",
    )
    n = stats["matched"]
    check(
        n
        == stats["matches"]
        == stats["reviewer_a"][SAT]
        == stats["reviewer_b"][SAT]
        == stats["confusion_matrix"][SAT][SAT]
        == h["human_submissions"]
        == h["review_contexts"]
        and all(stats[k] == {SAT: n, VIOL: 0, UNRESOLVED: 0} for k in ("reviewer_a", "reviewer_b"))
        and all(
            stats["confusion_matrix"][x][y] == (n if x == y == SAT else 0)
            for x in LABELS
            for y in LABELS
        )
        and stats["raw_agreement"] == stats["expected_agreement"] == 1
        and stats["kappa"] is None
        and stats["disagreement_count"]
        == stats["unresolved_count"]
        == stats["both_unresolved"]
        == 0,
        "Declaration agreement mismatch",
    )
    human = h["sources"][HUMAN[1]]
    check(
        human["contexts"]["consistent"] == human["contexts"]["total"] == n
        and h["pending_human_contexts"] == 0
        and human["assessments"]["consistent"]
        == human["assessments"]["total"]
        == h["previously_unlabelled"],
        "Incorrect human coverage",
    )


def provenance(protected: Row) -> Row:
    files = [
        "tools/declaration_agreement.py",
        "tools/review_inputs.py",
        "tools/reviewed_study.py",
        "docs/expert-review-limitations.md",
        "docs/final-empirical-summary.md",
    ]
    return dict(
        public_sha256={
            p.relative_to(ROOT).as_posix(): sha(p)
            for p in (E / "manifest.json", C / "manifest.json", ARCHIVE / "manifest.json")
        },
        lf_sha256={
            name: hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in files
        },
        protected=protected,
    )


def render(out: Path, summary: Row, actions: list[Row], stats: Row, protected: Row) -> None:
    check_reviews(summary, actions, stats)
    validation, scores = out / "validation", out / "sensitivity"
    validation.mkdir()
    scores.mkdir()
    rescore(scores, actions, summary)
    table(validation / "consensus.csv", actions)
    table(
        validation / "confusion-matrix.csv",
        [{"reviewer_a": x, **{y: stats["confusion_matrix"][x][y] for y in LABELS}} for x in LABELS],
    )
    document(validation / "agreement.json", stats)
    document(out / "summary.json", summary)
    document(out / "input-hashes.json", provenance(protected))
    d, h = summary["expert"], summary["declarations"]
    targets = Counter(r["target_expectation"] for r in actions)
    write(
        out / "README.md",
        f"""# Reviewed supplementary analysis v1

The [numerical reference](../../../docs/final-empirical-summary.md) and
[deferred recommendations](../../../docs/expert-review-limitations.md) describe the closed
campaign. All {d["eligible"]} mutation pairs across Astronomy Shop, eShop and TeaStore remain
in the [primary analysis](sensitivity/primary.csv). The expanded source, deployment and runtime
observations and original target labels are unchanged. No new subject execution took place.

## Completed human assessments

Reviewer A (software architect) and reviewer B (senior software engineer) rated the designs
independently.
The [original votes](../expert-validation-v1/README.md) matched on {d["matches"]}/{d["matched"]}
designs (unweighted κ = {d["kappa"]:.4f}). Both accepted {d["jointly_accepted"]}.
The [consensus meeting](validation/consensus.csv) covered all {d["adjudicated"]} other designs.
All {d["adjudication_counts"]["revise"]} still require technical revision. None was rejected.
The meeting produced one decision per case, so no second agreement statistic applies.
The null final acceptance count in [summary.json](summary.json) reflects outstanding work.

The same two reviewers independently rated {stats["matched"]} distinct blinded declaration
queries before reconciliation. Their {2 * stats["matched"]} individual ratings are separate
from the {h["previously_unlabelled"]} experimental rows in the
[existing mapping](../supplementary-v1/validation/declaration-context-mapping.csv).
The [matrix](validation/confusion-matrix.csv) has A in rows and B in columns.
The combined reviews agreed with the bounded verdicts on
{h["sources"][HUMAN[1]]["contexts"]["consistent"]}/{h["review_contexts"]} queries.
Both reviewers assigned SATISFIED throughout. Observed and expected agreement were 100%.
Unweighted κ is undefined (JSON null in the [agreement record](validation/agreement.json)).
The small, single-category sample and prior exposure limit interpretation. Agreement cannot
establish accuracy or discrimination between satisfied and violated cases.

## Comparisons

The [sensitivity table](sensitivity/reference-label-sensitivity.csv) preserves A (original),
B (positive targets only), C (documented baseline exclusions) and D (independent structural
labels unavailable). E is hypothetical. It substitutes {targets[SAT]} SATISFIED targets,
excludes {targets[UNRESOLVED]} unresolved targets and retains {targets["unchanged"]} unchanged
meeting targets. A binding alone does not establish invocation or runtime conformance.
Blank ratios are unavailable. The [accepted subset](sensitivity/accepted-designs.csv)
uses only initial joint acceptances with original labels. This post-hoc selection can be biased.
[Differences](sensitivity/differences.csv) subtract A from each alternative. Rate differences
use proportions. The historical sensitivity analysis covers three structural methods.

Unchanged analyses remain in their verified archives. See the
[ablations](../evaluation-v1/ablations.csv), [completeness](../completeness-v1/report.md),
[certificate audit](../supplementary-v1/certificates/certificate-independence.md),
[misses](../supplementary-v1/diagnostics/mutation-failure-analysis.md),
[comparator](../supplementary-v1/baselines/reflexion-baseline.md) and
[paired statistics](../supplementary-v1/sensitivity/statistical-summary.md).
Earlier human review status statements describe those releases only.

## Reproduction

Run `python tools/reviewed_study.py --verify` from the repository root to check the
[manifest](manifest.json), public parents, design votes, aggregate consistency and scoring.
For regeneration with the private records follow the
[protected replay instructions](../../../docs/reproduction.md#reviewed-supplement).
Public verification cannot authenticate private
ratings or reasons. [Input hashes](input-hashes.json) distinguish the earlier workbook digests,
current Excel exports and normalized CSV bytes. The reviewer file digests differ across
exports. The decision comparison, combined rationales and matrix reproduce exactly.
""",
    )
    files = hashes(out)
    document(
        out / "manifest.json",
        dict(
            release=RELEASE.name,
            artifacts_sha256=files,
            digest=fingerprint(files),
            algorithm="SHA-256",
        ),
    )


def run(out: Path, review: Path | None, replay: Path | None, verifying: bool) -> None:
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        if review and replay:
            normalized = folder / "normalized"
            protected = prepare(review, normalized)
            actions = consensus(normalized / ADJ)
            stats = load(normalized / "agreement.json")
            stats.pop("input_sha256")
            adj, decl = normalized / ADJ, normalized / COMPLETED
            verify(replay, inputs(adj, decl), adj, decl)
            summary = load(replay / "summary.json")
        else:
            check(verifying and not review and not replay, "Supply both protected inputs")
            verify(ARCHIVE, inputs(None, None))
            summary = load(out / "summary.json")
            protected = load(out / "input-hashes.json")["protected"]
            stats = load(out / "validation/agreement.json")
            actions = read(out / "validation/consensus.csv")
        release = folder / "release"
        release.mkdir()
        render(release, summary, actions, stats, protected)
        if replay:
            check(
                sha(replay / "sensitivity" / SCORES) == sha(release / "sensitivity" / SCORES),
                "Protected sensitivity differs",
            )
        if verifying:
            check(
                hashes(out) == hashes(release)
                and sha(out / "manifest.json") == sha(release / "manifest.json"),
                "Release drift",
            )
        else:
            shutil.copytree(release, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RELEASE)
    parser.add_argument("--review", type=Path, help="Original private review folder")
    parser.add_argument("--replay", type=Path, help="Protected supplementary analysis output")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.output, args.review, args.replay, args.verify)
    print(
        "Verified" if args.verify else "Built",
        args.output.name,
        "with protected inputs" if args.review else "from public records",
    )
