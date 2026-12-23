"""Render completeness analysis from measured ledgers, with no outcomes injected into inference."""

from pathlib import Path

import yaml
from completeness_evaluation import CLOSED, ECAC, METHODS, NAIVE, WITNESS, read
from completeness_figures import figures
from completeness_pins import DESIGN, PRIOR, ROOT
from report_evaluation import markdown, percent, publish, write

from archdrift.experiments.evaluation import FULL, Row


def pick(rows: list[Row], **keys: str) -> list[Row]:
    return [r for r in rows if all(r[k] == v for k, v in keys.items())]


def only(rows: list[Row], **keys: str) -> Row:
    (match,) = pick(rows, **keys)
    return match


def render(out: Path, plan: Row) -> None:
    (out / "tables").mkdir()
    risk = read(out / "risk-coverage.csv")
    full = pick(risk, view=FULL)
    naive = only(full, method=NAIVE)
    ecac = only(full, method=ECAC)
    utility = pick(read(out / "decision-utility.csv"), view=FULL)
    figures(out, full, utility)
    primary = [
        [
            "Method",
            "Hits",
            "P/R/F1",
            "Coverage",
            "Cond. acc.",
            "FS",
            "FV",
            "Unknown",
            "Located",
            "Absence",
            "Loss",
        ]
    ]
    for r in full:
        loss = only(utility, method=r["method"], scenario="Equal cost")
        primary.append(
            [
                r["method"],
                r["detected"] + "/" + r["mutations"],
                "/".join(f"{float(r[k]):.3f}" for k in ("precision", "recall", "f1")),
                percent(r["decision_coverage"]),
                percent(r["conditional_accuracy"]),
                r["incorrect_satisfactions"] + "/" + r["expected_violations"],
                r["false_positive"] + "/" + r["expected_satisfactions"],
                r["unknown"],
                r["traceable_decisions"] + "/" + r["definitive"],
                r["certified_absences"],
                loss["loss"],
            ]
        )
    comparison = publish(out, "primary", "Full structural mutant checks.", primary)
    agree = pick(
        read(out / "method-agreement.csv"),
        left=WITNESS,
        right=ECAC,
        stratum="all",
        intent="STRUCTURAL",
    )
    agreement = [["View", "Baseline", "Mutant"]]
    totals = pick(agree, view="stacked views")
    for view in sorted({r["view"] for r in agree if r["view"] != "stacked views"}):
        cells = [only(agree, view=view, role=role) for role in ("baseline", "mutant")]
        agreement.append([view, *[r["same"] + "/" + r["decisions"] for r in cells]])
    changed = sum(int(r["different"]) for r in totals)
    cert = read(out / "certificate-validation.csv")
    rejected = read(out / "certificate-rejections.csv")
    candidates = [["System", "Snapshots", "Issued", "Conflicts", "Empty inventories"]]
    for system in sorted({r["system"] for r in cert}):
        subset = pick(cert, system=system)
        candidates.append(
            [
                system,
                str(len({r["snapshot"] for r in subset})),
                str(len(subset)),
                str(len(pick(subset, validation="conflict"))),
                str(len(pick(subset, enumerated=""))),
            ]
        )
    impacts = pick(
        read(out / "completeness-impact.csv"), method=CLOSED, view="Bounded", population="all"
    )
    impact = [
        ["Role", "Eligible", "Before", "After", "Change (pp)", "To SAT", "To VIOL", "Unlabelled"]
    ]
    for r in impacts:
        impact.append(
            [
                r["role"],
                r["total"],
                r["before"],
                r["after"],
                f"{float(r['coverage_change']) * 100:+.1f}",
                r["unknown_to_sat"],
                r["unknown_to_viol"],
                r["changed_unlabelled"],
            ]
        )
    correct, errors, unlabelled = (
        sum(int(r["changed_" + k]) for r in impacts) for k in ("correct", "incorrect", "unlabelled")
    )
    resolved = correct + errors + unlabelled
    reviewed = [["Role", "Method", "Decided", "Correct", "False SAT", "False VIOL", "Unknown"]]
    for r in pick(risk, view="Bounded"):
        reviewed.append(
            [
                r["role"],
                r["method"],
                r["definitive"] + "/" + r["total"],
                str(int(r["true_positive"]) + int(r["true_negative"])),
                r["incorrect_satisfactions"],
                r["false_positive"],
                r["unknown"],
            ]
        )
    controls = read(out / "certificate-controls.csv")
    reviews = yaml.safe_load((ROOT / DESIGN / "declaration-review.yaml").read_bytes())
    removed = read(out / "removal-analysis.csv")
    bounded = pick(removed, view="Bounded", method=CLOSED)
    hits = sum(
        r["baseline_verdict"] == "SATISFIED"
        and r["mutant_verdict"] == "VIOLATED"
        and bool(r["mutant_proof_refs"])
        for r in bounded
    )
    removal = [["Case", "Intent", "Naive Union", "Witness only", "ECAC", "ECAC with proofs"]]
    notes = []
    for item in bounded:
        mid = item["mutation"]
        for intent in ("DECLARED", "POTENTIAL", "OBSERVED", "STRUCTURAL", "Bounded"):
            values = []
            for method in METHODS:
                result = only(
                    removed,
                    view="Bounded" if intent == "Bounded" else FULL,
                    mutation=mid,
                    intent="DECLARED" if intent == "Bounded" else intent,
                    method=method,
                )
                values.append(result["baseline_verdict"] + " → " + result["mutant_verdict"])
            removal.append([mid, intent, *values])
        notes.append(
            f"* **{mid}** {reviews[mid]['observation']} "
            f"[{item['contract']} proof](completeness-certificates.jsonl) "
            f"`{item['mutant_proof_refs']}`"
        )
    write(
        out / "removal-analysis.md",
        f"""# Post-hoc removal analysis

Each cell runs from baseline to mutant. Bounded means the DECLARED query over the named
descriptor projection. Ordinary DECLARED also admits other declaration languages.
A binding can be missing even when a source-level interaction remains possible.

{markdown(removal)}

{chr(10).join(notes)}

See the [role pairs](removal-analysis.csv), [support map](removal-witnesses.json) and
[patch review](../../../cases/study/completeness-v1/declaration-review.yaml).
The ordinary union can assume absence. Only a matched certificate can close a required
slot for ECAC. Removing the proof leaves the original incomplete decision. Neither
a removed registration nor a negative trace observation establishes runtime removal.
""",
    )
    intents = [["Role", "Intent", "SAT", "VIOL", "UNKNOWN", "Located / definitive"]]
    for r in pick(read(out / "intent-analysis.csv"), view=FULL, method=ECAC, stratum="all"):
        intents.append(
            [
                r["role"],
                r["intent"],
                r["satisfied"],
                r["violated"],
                r["unknown"],
                r["traceable_decisions"] + "/" + r["definitive"],
            ]
        )
    losses = [["Scenario", "Costs (FS/FV/U)", *METHODS]]
    for name, costs in plan["hypothetical_costs"].items():
        losses.append(
            [
                name,
                "/".join(map(str, costs)),
                *[only(utility, scenario=name, method=m)["loss"] for m in METHODS],
            ]
        )
    grid = pick(read(out / "cost-sensitivity.csv"), view=FULL)
    gain_fs, gain_fv, extra = (
        int(naive["incorrect_satisfactions"]) - int(ecac["incorrect_satisfactions"]),
        int(naive["false_positive"]) - int(ecac["false_positive"]),
        int(ecac["unknown"]) - int(naive["unknown"]),
    )
    cheaper = sum(int(r["ecac_minus_union"]) < 0 for r in grid)
    tie = len(pick(grid, ecac_minus_union="0"))
    identical = (
        len(
            {
                (r["incorrect_satisfactions"], r["false_positive"], r["unknown"])
                for r in full
                if r["method"] != NAIVE
            }
        )
        == 1
    )
    loss_comparison = (
        "ECAC, Witness-Only Union and the scoped variant have identical loss coefficients."
        if identical
        else "See the per-method coefficients in the utility ledger."
    )
    write(
        out / "break-even-analysis.md",
        f"""# Decision loss and break-even conditions

For each labelled stratum, L = C_FS × N_FS + C_FV × N_FV + C_U × N_U.
Subtract the alternatives' observed counts before multiplying by costs.
These hypothetical coefficients are illustrative. They are unrelated to measured review time.

For the {naive["total"]} full structural mutant decisions ECAC has lower loss than Naive Union
exactly when **{gain_fs} C_FS + {gain_fv} C_FV > {extra} C_U**. Equality is a tie.
{loss_comparison}
A declaration certificate cannot close structural absence.

The [grid](cost-sensitivity.csv) crosses FS costs {plan["grid"]["false_satisfaction"]},
FV costs {plan["grid"]["false_violation"]} and UNKNOWN costs {plan["grid"]["unknown"]}.
ECAC is cheaper than Naive Union in {cheaper}/{len(grid)} full-view combinations and ties in
{tie}. Grid proportions depend on the chosen coefficients and have no probabilistic meaning.

On the separately reviewed declaration targets, each correct transition from UNKNOWN saves
C_U. There are {correct} such transitions and {errors} newly incorrect decisions. See the
[role-specific losses](decision-utility.csv). No utility is assigned to unlabelled outcomes.
""",
    )
    novelty = (
        f"The scoped analysis produced {correct} additional label-consistent answers "
        f"beyond witness-based abstention. Structural disagreements with Witness-Only "
        f"Union numbered {changed}. The narrow language and reused inputs constrain the claim."
    )
    write(
        out / "publication-readiness.md",
        f"""# ADDITIONAL TARGETED VALIDATION REQUIRED

{novelty}

Of {resolved} additional role decisions, {unlabelled} remain unscored and {errors} disagree with
the available check labels. The narrower removal question yielded {hits}/{len(bounded)}
certified losses of required declarations. The corresponding source and runtime questions
remain separate. Naive Union can reach the same answers by assumption in these selected
examples. Only the scoped proof identifies the boundary on which absence was checked.

The risk and coverage comparison is defensible as a description of these operating points.
The cost rankings are conditional on hypothetical weights. The structural experiment
does not establish a general benefit over witness-based abstention. Shared inputs, retrospective
selection and pending independent adjudication rule out a broad novelty claim.

Before submission, independently review the change and scope labels, especially the currently
unlabelled transitions. Challenge the declaration grammars on withheld artifacts and assess
whether the observed improvement persists outside these examples. Report the null structural
comparison and the unsuccessful cases alongside any narrower claim.
""",
    )
    changed_rows = pick(
        read(out / "verdict-transitions.csv"), method=CLOSED, view="Bounded", changed="True"
    )
    template = (ROOT / DESIGN / "report-template.md").read_text(encoding="utf-8")
    write(
        out / "report.md",
        template.format(
            mutations=ecac["mutations"],
            hits=ecac["detected"],
            different=changed,
            comparisons=sum(int(r["decisions"]) for r in totals),
            resolved=resolved,
            distinct_baselines=len(
                {(r["scope"], r["contract"]) for r in changed_rows if r["role"] == "baseline"}
            ),
            distinct_mutants=len({r["mutation"] for r in changed_rows if r["role"] == "mutant"}),
            correct=correct,
            errors=errors,
            unlabelled=unlabelled,
            comparison=comparison,
            decisions=ecac["total"],
            agreement=publish(
                out, "agreement", "Witness-only and ECAC agreement by role.", agreement
            ),
            baseline_checks=only(totals, role="baseline")["decisions"],
            mutant_checks=only(totals, role="mutant")["decisions"],
            certificate_table=publish(
                out, "certificates", "Bounded declaration inventories.", candidates
            ),
            artifacts=len({r["snapshot"] for r in cert}),
            issued=len(cert),
            conflicts=len(pick(cert, validation="conflict")),
            bundle_rejections=len(pick(rejected, selector="descriptor bundle")),
            boundary_rejections=len(pick(rejected, selector="published port or ingress")),
            impact=publish(
                out, "coverage", "Coverage in the bounded declaration population.", impact
            ),
            synthetic_conflicts=len(pick(controls, conflict="True")),
            synthetic_total=len(controls),
            reviewed=publish(out, "reviewed", "Separately anchored declaration targets.", reviewed),
            removal_hits=hits,
            removal_total=len(bounded),
            utility=publish(out, "loss", "Illustrative loss on full-view mutant checks.", losses),
            naive_effectiveness=percent(naive["overall_effectiveness"]),
            ecac_effectiveness=percent(ecac["overall_effectiveness"]),
            intent=publish(out, "intent", "Certificate-free ECAC by intent.", intents),
            novelty=novelty,
        ),
    )
    # Fit the wide master comparison in a two-column manuscript.
    tex = out / "tables.tex"
    body = tex.read_text(encoding="utf-8")
    body = body.replace(r"\begin{tabular}", r"\resizebox{\linewidth}{!}{\begin{tabular}", 1)
    body = body.replace(r"\end{tabular}", r"\end{tabular}}", 1)
    tex.write_text("% Requires graphicx\n" + body, encoding="utf-8", newline="\n")
    cases(out)


def cases(out: Path) -> None:
    cells = pick(read(out / "intent-aware-decisions.csv"), method=ECAC, role="mutant", view=FULL)
    examples = [["Case", "Target", "Declared", "Potential", "Observed", "Structural"]]
    for row in read(ROOT / PRIOR / "mutation-catalog.csv"):
        if row["status"] == "historical":
            continue
        mid = row["mutation"]
        for cid in row["violations"].split("|"):
            examples.append(
                [
                    mid,
                    cid,
                    *[
                        only(cells, mutation=mid, contract=cid, intent=i)["verdict"]
                        for i in ("DECLARED", "POTENTIAL", "OBSERVED", "STRUCTURAL")
                    ],
                ]
            )
    write(
        out / "representative-cases.md",
        f"""# Intent and extraction limits

The table retains every extension target under certificate-free ECAC on mutant inputs.
Intent distributions are descriptive. Structural labels cannot certify family-specific accuracy.

{markdown(examples)}

## Same endpoints, different claims

ES-M06 removes the direct WebhookClient AppHost reference. The client registration still
targets webhooks-api in source. The [removal witnesses](removal-witnesses.json) preserve
the DIRECT_SERVICE_URI locator. AS-M07 drops AD_ADDR and changes the ad gateway. TS-M06
drops REGISTRY_HOST, which leaves application defaults possible. Only the named projections
can support the corresponding negative declarations. A source witness and a missing binding
concern different predicates. They do not constitute an inventory conflict.

## Extraction limits

The [paired additions](../evaluation-v1/per-mutation.csv) for TS-M07 and TS-M08 contain
auth CALLS db and image CALLS db. The intended predicate uses READS_FROM database.
Identity and relation type both differ. Closing a registry slot cannot establish data access.
AS-M02 also has an unresolved source expression. The [gap table](evidence-gap-analysis.csv)
repeats role-level resolution counts for context. Do not sum them across contracts or
attribute a particular abstention to that expression without another witness.

A proxy route in AS-M09, external endpoint annotation in ES-M09 and published loopback
port in TS-M09 do not supply the required canonical exposure predicates. AS-M08 has a
direct checkout-to-quote bypass. ES-M08 and TS-M08 require datastore access semantics that
the service binding projections cannot supply. TS-M10 illustrates a runtime witness with
no corresponding positive static target. No adapters or historical aliases were changed.

## Decision limits

UNKNOWN can follow from missing legacy endpoints, unsupported negative assumptions,
incomplete family inventories or conflicts. A positive witness can settle a violation despite
a gap in another obligation. The [decision ledger](intent-aware-decisions.csv) keeps gaps and
proofs separately. Synthetic conflicts demonstrate abstention in isolation.
""",
    )
