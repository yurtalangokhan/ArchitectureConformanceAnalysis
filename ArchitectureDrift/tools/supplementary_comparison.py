"""Matched decisions, label sensitivity and a limited structural comparison."""

import json
from collections import Counter
from itertools import product
from pathlib import Path

import yaml
from completeness_evaluation import CLOSED, ECAC, METHODS, NAIVE, WITNESS, read
from completeness_pins import ROOT
from report_evaluation import write
from supplementary_artifacts import check
from supplementary_validation import KEY, SAT, UNK, VIOL, C, E, Index, index

from archdrift.experiments.evaluation import EXPANDED, FULL, ROLES, Row
from archdrift.experiments.evaluation_metrics import prf, ratio
from archdrift.experiments.evaluation_replay import table

BOUNDED = "Bounded"
PRIMARY = (NAIVE, WITNESS, ECAC)
VERDICTS = (SAT, VIOL, UNK)


def match(rows: list[Row], methods: tuple[str, ...]) -> Index:
    result: Index = {}
    for (*unit, method), row in index(rows, "view", *KEY, "method").items():
        check(row["verdict"] in VERDICTS, "Invalid verdict")
        result.setdefault(tuple(unit), {})[method] = row
    for key, items in result.items():
        check(
            set(items) == set(methods)
            and all(
                len({r[k] for r in items.values()}) == 1
                for k in ("system", "type", "intent", "scope")
            ),
            f"Unmatched decision {key}",
        )
    return result


def ledger(specs: dict[str, Row], mapping: Index) -> Index:
    rows = [
        r
        for r in read(C / "intent-aware-decisions.csv")
        if r["method"] in METHODS and (r["intent"] == "STRUCTURAL" or r["view"] == BOUNDED)
    ]
    pairs = match(rows, METHODS)
    historical = index(
        [r for r in read(E / "contract-decisions.csv") if r["profile"] == EXPANDED],
        "view",
        "mutation",
        "contract",
        "method",
    )
    check(
        {key[1:] for key in pairs if key[0] == BOUNDED} == mapping.keys(),
        "Unmatched bounded decisions",
    )
    expected = {(view, m, role, c) for view, m, c, _ in historical for role in ROLES}
    check({k for k in pairs if k[0] != BOUNDED} == expected, "Unmatched structural IDs")
    support = json.loads((C / "support.json").read_bytes())
    for (view, m, role, c), items in pairs.items():
        check(items[ECAC]["system"] == specs[m]["system"], f"Subject mismatch {m}")
        for method, r in items.items():
            refs = set((r["positive_refs"] + "|" + r["proof_refs"]).split("|")) - {""}
            check(
                refs <= support.keys()
                and (r["located"] == "True")
                == (bool(refs) and all(support[k].get("locator") for k in refs)),
                "Unmatched provenance",
            )
            if view == BOUNDED:
                link = mapping[m, role, c]
                check(
                    r["scope"] == link["scope"]
                    and (items[ECAC]["verdict"], items[CLOSED]["verdict"])
                    == (link["before"], link["after"]),
                    "Bounded transition mismatch",
                )
                r["label"] = link["existing_label"]
            else:
                targeted = c in specs[m]["violations"].split("|")
                r["label"] = (VIOL if targeted else SAT) if role == "mutant" else ""
                if method in (NAIVE, ECAC):
                    old = historical[view, m, c, method]
                    check(
                        (r["verdict"], r["positive_refs"], targeted)
                        == (old[role], old[role + "_support"], old["model_positive"] == "True"),
                        f"Structural mismatch {m}/{c}",
                    )
    return pairs


def score(rows: list[Row], *, positive_only: bool = False) -> Row:
    check(all(r["label"] in (SAT, VIOL) for r in rows), "Missing reference label")
    cell = Counter((r["label"], r["verdict"]) for r in rows)
    n = len(rows)
    pos = sum(r["label"] == VIOL for r in rows)
    unknown = sum(r["verdict"] == UNK for r in rows)
    tp, tn = cell[VIOL, VIOL], cell[SAT, SAT]
    fs, fv = cell[VIOL, SAT], cell[SAT, VIOL]
    decided = n - unknown
    result = dict(
        total=n,
        expected_violations=pos,
        definitive=decided,
        unknown=unknown,
        true_positive=tp,
        incorrect_satisfactions=fs,
        decision_coverage=ratio(decided, n),
        contract_recall=ratio(tp, pos),
        incorrect_satisfaction_rate=ratio(fs, pos),
        traceable_decisions=sum(r.get("located") == "True" and r["verdict"] != UNK for r in rows),
    )
    if not positive_only:
        result.update(
            expected_satisfactions=n - pos,
            true_negative=tn,
            false_positive=fv,
            incorrect_violation_rate=ratio(fv, n - pos),
            conditional_accuracy=ratio(tp + tn, decided),
            effectiveness=ratio(tp + tn, n),
            **prf("contract", tp, fv, pos - tp),
        )
    return result


def transition(before: str, after: str) -> str:
    if before == VIOL:
        return {SAT: "disappearing", UNK: "unresolved after violation", VIOL: "persistent"}[after]
    if after == VIOL:
        return "newly observed"
    return "unresolved" if UNK in (before, after) else "stable satisfaction"


def sensitivity(out: Path, pairs: Index, changes: dict[str, str]) -> Row:
    historical = read(E.parent / "baseline-v1/baseline-violations.csv")
    excluded = {
        (r["mutation"], r["contract"])
        for r in historical
        if r["mode"] == "FUSED" and int(r["baseline_records"]) > 0
    }
    metrics = read(E / "metrics.csv")
    cases = []
    comparisons = []
    ids = {(m, c) for view, m, role, c in pairs if view == FULL and role == "mutant"}
    check(excluded <= ids, "Unknown baseline exclusion")
    for method in PRIMARY:
        data = {}
        for m, c in sorted(ids):
            before, after = (pairs[FULL, m, role, c][method] for role in ROLES)
            data[m, c] = after
            cases.append(
                dict(
                    mutation=m,
                    contract=c,
                    method=method,
                    label=after["label"],
                    baseline=before["verdict"],
                    mutant=after["verdict"],
                    transition=transition(before["verdict"], after["verdict"]),
                    baseline_reason=before["reason"],
                    mutant_reason=after["reason"],
                    excluded_from_C=(m, c) in excluded,
                    baseline_support=before["positive_refs"],
                    mutant_support=after["positive_refs"],
                )
            )
        subsets = [
            ("A_reference", data, ""),
            ("B_target_only", {k: r for k, r in data.items() if r["label"] == VIOL}, "non-target"),
            (
                "C_baseline_aware",
                {k: r for k, r in data.items() if k not in excluded},
                "documented FUSED baseline violation",
            ),
            ("D_independent_structural", {}, "no independent structural labels"),
        ]
        if changes:
            updated = {
                k: dict(r, label=changes.get(k[0], VIOL) if r["label"] == VIOL else SAT)
                for k, r in data.items()
            }
            subsets.append(
                (
                    "E_adjudication_v1",
                    {k: r for k, r in updated.items() if r["label"] != "UNRESOLVED"},
                    "unresolved target",
                )
            )
        for scenario, subset, reason in subsets:
            result = (
                score(list(subset.values()), positive_only=scenario.startswith("B"))
                if subset
                else {"total": 0}
            )
            comparisons.append(
                dict(
                    scenario=scenario,
                    method=method,
                    **result,
                    excluded=len(ids) - len(subset),
                    exclusion_reason=reason,
                    excluded_ids="|".join(f"{m}/{c}" for m, c in sorted(ids - subset.keys())),
                )
            )
            if scenario.startswith("A") and method != WITNESS:
                [orig] = [
                    x
                    for x in metrics
                    if x["method"] == method
                    and x["profile"] == EXPANDED
                    and x["view"] == FULL
                    and x["scope"] == x["group"] == "all"
                ]
                check(
                    all(float(orig[k]) == v for k, v in result.items() if k in orig),
                    f"Primary scoring changed for {method}",
                )
    table(out / "reference-label-sensitivity.csv", comparisons)
    table(out / "baseline-aware-cases.csv", cases)
    write(
        out / "ground-truth-sensitivity.md",
        """# Structural label sensitivity

[A](reference-label-sensitivity.csv) uses the frozen mutant targets and assumes satisfaction
elsewhere. B retains targets alone. Precision, specificity and false violation rates require
negative labels. C excludes the same documented baseline cases for every method using
[the earlier FUSED ledger](../../baseline-v1/baseline-violations.csv). This is observational
selection based on recorded positive support. Unsupported baseline inferences such as
Naive Union on ES-C008 do not qualify. No case has been relabelled for A through C.

[Transitions](baseline-aware-cases.csv) distinguish persistence and new observations.
AS-M02 and AS-M03 both retain checkout to recommendation runtime spans on AS-C001.
These count as incorrect violations under A despite predating the intervention. ES-M06
removes an AppHost reference. The retained source client at line 19 still witnesses
a potential interaction, producing structural satisfaction on ES-C006 against a positive
target. See the support IDs in [witnesses](../../evaluation-v1/witnesses.json).
Loss of evidence leaves an unresolved transition unless the later verdict is definitive.
A newly observed violation need not have been introduced by the patch.

D has no independently labelled structural subset. The
[bounded findings](../validation/declaration-validation.md)
address a different intent. Design ratings cannot fill this gap. E is emitted only for
explicit adjudicated target changes. It preserves the original non-target assumptions.
Blank metrics are unavailable. Recall divides correct violations by all positive targets,
conditional accuracy divides correct decisions by definitive decisions and effectiveness
uses the entire included population.
""",
    )
    return {
        r["scenario"] + "/" + r["method"]: {k: v for k, v in r.items() if k != "excluded_ids"}
        for r in comparisons
    }


def basis(r: Row) -> str:
    if r["verdict"] == UNK:
        return "abstention"
    if r["proof_refs"]:
        return "certified absence"
    if r["reason"] == "LEGACY_ASSUMED_ABSENCE":
        return "assumed absence"
    return "positive witness" if r["positive_refs"] else "unlocated"


def outcome(r: Row) -> str:
    if not r["label"]:
        return "unlabelled"
    if r["verdict"] == UNK:
        return "unknown"
    return "correct" if r["label"] == r["verdict"] else "incorrect"


def transitions(out: Path, pairs: Index, scenarios: Row) -> Row:
    matrices, details = [], []
    summaries: list[Row] = []
    stacked = {}
    agreement = read(C / "method-agreement.csv")
    discordant = Counter(
        (r["view"], r["role"], r["left"], r["right"])
        for r in read(C / "method-disagreements.csv")
        if r["view"] == BOUNDED or r["intent"] == "STRUCTURAL"
    )
    for role in ROLES:
        structural = [group for (v, _, s, _), group in pairs.items() if v != BOUNDED and role == s]
        same = sum(g[WITNESS]["verdict"] == g[ECAC]["verdict"] for g in structural)
        [archived] = [
            r
            for r in agreement
            if r["role"] == role
            and r["intent"] == "STRUCTURAL"
            and r["left"] == WITNESS
            and r["right"] == ECAC
            and r["stratum"] == "all"
            and r["view"] == "stacked views"
        ]
        check(
            (same, len(structural)) == (int(archived["same"]), int(archived["decisions"])),
            "Structural agreement differs",
        )
        stacked[role] = dict(same=same, total=len(structural))
        for view in (FULL, BOUNDED):
            groups = [g for (v, _, s, _), g in sorted(pairs.items()) if v == view and s == role]
            for left, right in (
                (NAIVE, WITNESS),
                (NAIVE, ECAC),
                (WITNESS, ECAC),
                (ECAC, CLOSED),
                (NAIVE, CLOSED),
            ):
                if view == FULL and left == NAIVE and right == CLOSED:
                    continue
                key = dict(view=view, role=role, left=left, right=right)
                cells: Counter[tuple[str, str]] = Counter()
                effects: Counter[str] = Counter()
                for group in groups:
                    a, b = group[left], group[right]
                    x, y = a["verdict"], b["verdict"]
                    cells[x, y] += 1
                    effects[outcome(a) + "_to_" + outcome(b)] += 1
                    effects["same_verdict_changed_basis"] += int(x == y and basis(a) != basis(b))
                    effects["assumed_to_certified"] += int(
                        x == y and basis(a) == "assumed absence" and basis(b) == "certified absence"
                    )
                    if x != y or basis(a) != basis(b):
                        details.append(
                            dict(
                                key,
                                mutation=a["mutation"],
                                contract=a["contract"],
                                before=x,
                                after=y,
                                left_basis=basis(a),
                                right_basis=basis(b),
                                label=a["label"],
                                before_quality=outcome(a),
                                after_quality=outcome(b),
                                proof_refs=b["proof_refs"],
                            )
                        )
                for x, y in product(VERDICTS, repeat=2):
                    matrices.append(dict(key, before=x, after=y, count=cells[x, y]))
                for i, method in enumerate((left, right)):
                    marginal = Counter(g[method]["verdict"] for g in groups)
                    check(
                        all(
                            sum(n for k, n in cells.items() if k[i] == x) == marginal[x]
                            for x in VERDICTS
                        ),
                        "Matrix marginal mismatch",
                    )
                labelled = sum(bool(g[left]["label"]) for g in groups)
                summary = dict(
                    key,
                    matched=len(groups),
                    labelled=labelled,
                    changed=sum(n for (x, y), n in cells.items() if x != y),
                    same_verdict_changed_basis=effects["same_verdict_changed_basis"],
                    assumed_to_certified=effects["assumed_to_certified"],
                )
                check(
                    summary["changed"] == discordant[view, role, left, right],
                    f"Disagreement count mismatch {key}",
                )
                for u, v in product(("correct", "incorrect", "unknown"), repeat=2):
                    field = u + "_to_" + v
                    summary[field] = effects[field] if labelled else None
                for method, side in ((left, "left"), (right, "right")):
                    summary[side + "_located"] = sum(
                        g[method]["located"] == "True" and g[method]["verdict"] != UNK
                        for g in groups
                    )
                    summary[side + "_unknown"] = sum(g[method]["verdict"] == UNK for g in groups)
                summaries.append(summary)
    table(out / "decision-transition-matrices.csv", matrices)
    table(out / "decision-transition-details.csv", details)
    table(out / "decision-justification-summary.csv", summaries)
    a, b = (scenarios["A_reference/" + method] for method in (NAIVE, ECAC))
    fs, fv, u = (b[k] - a[k] for k in ("incorrect_satisfactions", "false_positive", "unknown"))
    threshold = ratio(u, -fs - fv)
    [primary] = [
        r
        for r in summaries
        if r["view"] == FULL and r["role"] == "mutant" and r["left"] == NAIVE and r["right"] == ECAC
    ]
    assumed = sum(
        r["assumed_to_certified"]
        for r in summaries
        if r["left"] == NAIVE and r["right"] == CLOSED and r["view"] == BOUNDED
    )
    write(
        out / "abstention-analysis.md",
        f"""# Matched decision changes

The [matrices](decision-transition-matrices.csv) include zero cells. Keys combine view,
role, mutation and contract within each intent, with equal subject, type and scope required.
[Details](decision-transition-details.csv) retain all verdict or justification class changes.
The [summary](decision-justification-summary.csv) counts located definitive decisions and
uses only the archived mutant structural labels or separate signed patch labels for correctness.
Structural baselines have no correctness scores. Right-side unknown counts include all rows.
The supplementary text checks remain separate. Equal verdicts can rest on different grounds.
Naive Union assumed absence on {assumed} bounded decisions with identical certificate-backed
verdicts. The proof references resolve in [support](../../completeness-v1/support.json).

On the {primary["matched"]} full mutant decisions, ECAC retained
{primary["correct_to_correct"]} correct and {primary["incorrect_to_incorrect"]} incorrect
Naive Union verdicts. It abstained on {primary["correct_to_unknown"]} previously correct
and {primary["incorrect_to_unknown"]} previously incorrect decisions.
{primary["unknown_to_unknown"]} checks remained unknown. Fewer errors here reflect
abstention. Correctness among definitive verdicts can rise as overall effectiveness falls.

The full mutant loss difference ECAC minus Naive Union is
{fs} × incorrect satisfaction cost {fv:+d} × incorrect violation cost {u:+d} × unknown cost.
Equal error costs break even at {threshold:.4f} times the unresolved cost in this corpus.
These are hypothetical costs. Witness-Only Union and ECAC agree on
{sum(x["same"] for x in stacked.values())}/{sum(x["total"] for x in stacked.values())}
structural checks across views. These repeated decisions share roles and mutations.
""",
    )
    return dict(
        structural_agreement=stacked,
        primary_transition=primary,
        assumed_to_certified=assumed,
        loss_coefficients=[fs, fv, u],
        break_even=threshold,
    )


def discrepancy(reference: set[str], observed: set[str], nodes: set[str]) -> dict[str, set[str]]:
    mapped = {edge for edge in observed if {edge.split()[0], edge.split()[2]} <= nodes}
    return dict(
        convergence=reference & mapped,
        divergence=mapped - reference,
        absence=reference - mapped,
        unmapped=observed - mapped,
    )


def direct_policy(contract: Row, reference: set[str], nodes: set[str]) -> tuple[str, str]:
    if contract["type"] not in {"REQUIRED_RELATION", "FORBIDDEN_RELATION"}:
        return "", "compound or quantified policy"
    if {contract["source"], contract["target"]} - nodes:
        return "", "endpoint outside reference mapping"
    edge = " ".join(contract[k] for k in ("source", "relation", "target"))
    if (edge in reference) != (contract["type"] == "REQUIRED_RELATION"):
        return "", "reference and explicit policy incompatible"
    return edge, ""


def reflexion(out: Path, specs: dict[str, Row], pairs: Index) -> Row:
    name = "Reflexion Model-inspired structural baseline"
    graphs = index(read(E / "per-mutation.csv"), "mutation", "method")
    check(set(graphs) == set(product(specs, (NAIVE, ECAC))), "Missing paired graphs")
    comparison, eligibility = [], []
    totals: Counter[str] = Counter()
    scores: dict[str, list[Row]] = {k: [] for k in (name, NAIVE, ECAC)}
    hits: Counter[str] = Counter()
    excluded = []
    for m, s in sorted(specs.items()):
        graph = graphs[m, ECAC]
        model = yaml.safe_load((ROOT / s["reference"]).read_bytes())
        nodes = {x["id"] for x in model["nodes"]}
        reference = {
            " ".join(e[k] for k in ("source", "relation", "target")) for e in model["relations"]
        }
        changes = {}
        result: Row = dict(mutation=m, reference=s["reference"])
        for role in ROLES:
            check(
                graph[role + "_relations"] == graphs[m, NAIVE][role + "_relations"],
                f"Different role graphs {m}/{role}",
            )
            observed = set(graph[role + "_relations"].split("|")) - {""}
            diff = changes[role] = discrepancy(reference, observed, nodes)
            check(
                diff["absence"] == set(graph[role + "_reference_unseen"].split("|")) - {""}
                and diff["divergence"] | diff["unmapped"]
                == set(graph[role + "_reference_extra"].split("|")) - {""},
                "Reference delta mismatch",
            )
            for k, v in diff.items():
                result[role + "_" + k] = len(v)
                totals[role + "_" + k] += len(v)
        eligible = set()
        new: dict[str, set[str]] = {k: set() for k in scores}
        for contract in s["policies"].values():
            c = contract["id"]
            edge, reason = direct_policy(contract, reference, nodes)
            row = dict(
                mutation=m,
                contract=c,
                type=contract["type"],
                selector=edge,
                eligible=bool(edge),
                exclusion=reason,
            )
            eligibility.append(row)
            if not edge:
                continue
            eligible.add(c)
            discrepancy_type = "absence" if edge in reference else "divergence"
            verdicts = [VIOL if edge in changes[role][discrepancy_type] else SAT for role in ROLES]
            row.update(baseline=verdicts[0], mutant=verdicts[1])
            # Labels and comparator methods enter only after prediction.
            frozen = pairs[FULL, m, "mutant", c]
            scores[name].append(dict(verdict=verdicts[1], label=frozen[ECAC]["label"]))
            for method in scores:
                if method == name:
                    before, after = verdicts
                else:
                    scores[method].append(frozen[method])
                    before, after = (pairs[FULL, m, role, c][method]["verdict"] for role in ROLES)
                if before != VIOL and after == VIOL:
                    new[method].add(c)
        targets = set(s["violations"].split("|"))
        result["eligible_targets"] = targets <= eligible
        if targets <= eligible:
            for method in scores:
                hit = targets <= new[method] and int(graph["structural_fn"]) == 0
                result[method] = hit
                hits[method] += int(hit)
        else:
            excluded.append(m)
        comparison.append(result)
    table(out / "reflexion-comparison.csv", comparison)
    table(out / "reflexion-eligibility.csv", eligibility)
    metrics = {k: score(v) for k, v in scores.items()}
    metrics[name].pop("traceable_decisions")
    same = sum(
        r["verdict"] == other["verdict"]
        for r, other in zip(scores[name], scores[NAIVE], strict=True)
    )
    n = len(scores[name])
    summary = dict(
        eligible_mutations=len(specs) - len(excluded),
        excluded_mutations=excluded,
        eligible_mutant_assessments=n,
        excluded_assessments=len(eligibility) - n,
        paired_hits=hits,
        metrics=metrics,
        matching_naive=same,
        **totals,
    )
    lines = "\n".join(
        f"| {k} | {hits[k]} | {v['definitive']} | {v['true_positive']} | "
        f"{v['incorrect_satisfactions']} | {v['false_positive']} |"
        for k, v in metrics.items()
    )
    write(
        out / "reflexion-baseline.md",
        f"""# {name}

[Graph counts](reflexion-comparison.csv) use the canonical role relation sets already
exported in per-mutation.csv. Exact directed typed identities map only between named
reference nodes. Convergence is the intersection, divergence the observed difference
and absence the reference difference. Unmapped endpoints remain separate. Both
differences reconcile with the archived graph deltas. Repeated baselines count by role.

References are partial. Extra edges alone cannot establish violations. Missing observations
cannot demonstrate nonexistence. The [eligibility ledger](reflexion-eligibility.csv)
projects discrepancies onto explicit required and forbidden triples compatible with the
model. This closed-world scoring convention assumes satisfaction of unobserved prohibitions
and violation of unseen requirements. Compound and quantified policies are excluded.

All methods share {n}/{len(eligibility)} mutant checks and {len(specs) - len(excluded)}/{len(specs)}
mutations with every target eligible. Hits also require the original structural edit score
and newly violated targets. Metrics in [summary](../summary.json) retain model negatives.

| Method | Hits | Definitive | Correct violations | Incorrect satisfaction | Incorrect violation |
|---|---:|---:|---:|---:|---:|
{lines}

The projection matches Naive Union on {same}/{n} mutant verdicts. On explicit triples with
mapped endpoints and no missing nodes the closed-world rules are redundant. This limited
comparison gives no independent performance ranking or replication of the original method.
""",
    )
    return summary
