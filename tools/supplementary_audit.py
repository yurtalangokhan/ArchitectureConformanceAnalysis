"""Retrospective evidence diagnostics and system-level sensitivity."""

import json
from collections import Counter
from pathlib import Path

import yaml
from completeness_evaluation import CLOSED, ECAC, NAIVE, WITNESS, controls, read
from completeness_pins import ROOT
from report_evaluation import write
from supplementary_artifacts import check
from supplementary_comparison import score
from supplementary_validation import UNK, VIOL, C, E, Index, by_id, index

from archdrift.analysis.coverage import CompleteSlice
from archdrift.experiments.corpus import PROFILE
from archdrift.experiments.evaluation import EXPANDED, FULL, Row, edges
from archdrift.experiments.evaluation_metrics import paired
from archdrift.experiments.evaluation_replay import document, table


def certificates(out: Path) -> Row:
    validations = read(C / "certificate-validation.csv")
    proofs = index(
        [
            json.loads(s)
            for s in (C / "completeness-certificates.jsonl").read_text(encoding="utf8").splitlines()
        ],
        "proof",
    )
    check(index(validations, "proof").keys() == proofs.keys(), "Certificate join mismatch")
    for row in validations:
        cert = CompleteSlice.model_validate(proofs[row["proof"],]["certificate"])
        check(
            (cert.scope_id, cert.graph.revision, cert.proof.fingerprint(), edges(cert.inventory))
            == (row["scope"], row["revision"], row["proof"], row["enumerated"])
            and (row["validation"] == "verified") == (row["observed"] == row["enumerated"]),
            f"Certificate mismatch {row['proof']}",
        )
    rejected = Counter(r["selector"] for r in read(C / "certificate-rejections.csv"))
    synthetic = controls()
    check(
        [{k: str(v) for k, v in r.items()} for r in synthetic]
        == read(C / "certificate-controls.csv"),
        "Control replay mismatch",
    )
    empty = sum(not r["enumerated"] for r in validations)
    counts = dict(
        matched_snapshots=len({r["snapshot"] for r in validations}),
        issued=len(validations),
        empty=empty,
        nonempty=len(validations) - empty,
        conflicts=sum(r["validation"] == "conflict" for r in validations),
        rejections_by_unit=rejected,
        synthetic_controls=len(synthetic),
        synthetic_conflicts=sum(r["conflict"] for r in synthetic),
    )
    document(out / "certificate-audit-summary.json", counts)
    matrix: list[Row] = []
    for system, relation, files, scope, reject, limit in [
        (
            "astronomy-shop",
            "CALLS",
            "compose.yaml, compose.full.yaml, address-defaults.json",
            "Service _ADDR slots under pinned defaults, excluding self",
            "Overridden slots, unresolved defaults, inconsistent hosts or ports",
            "Overrides and proxy behavior outside the profile",
        ),
        (
            "teastore",
            "CALLS",
            "docker-compose_default.yaml",
            "Explicit service _ADDR entries",
            "Unknown or inconsistent service address",
            "Database configuration and aliases",
        ),
        (
            "teastore",
            "DISCOVERS_VIA",
            "docker-compose_default.yaml",
            "Explicit REGISTRY_HOST entries selecting a registry",
            "Ambiguous or unresolved registry",
            "Inherited registry defaults",
        ),
        (
            "eshop",
            "CALLS",
            "src/eShop.AppHost/Program.cs",
            "Unconditional AddProject initializer WithReference to named projects",
            "Conditional, duplicate, reassigned, unresolved or unsupported chains",
            "Infrastructure, callbacks and helper bodies",
        ),
    ]:
        group = [r for r in validations if r["system"] == system and r["relation"] == relation]
        matrix.append(
            dict(
                system=system,
                intent="DECLARED",
                relation=relation,
                issued=len(group),
                artifacts=files,
                identity="revision, variant, acquisition, snapshot and hashes",
                selector="one source, all mapped destinations in projection",
                enumeration=scope,
                support="located proof and projected observations",
                rejection=reject,
                excluded=limit,
            )
        )
    check(sum(r["issued"] for r in matrix) == counts["issued"], "Unhandled certificate language")
    table(out / "certificate-scope-matrix.csv", matrix)
    write(
        out / "certificate-independence.md",
        """# How independent are the checks?

The [scope matrix](certificate-scope-matrix.csv) specifies finite outgoing selectors.
Binding requires the subject revision, role variant, acquisition, descriptor and companion
digests, observation snapshot and a located proof. All obligations must fit the named
boundary. Duplicate or merged keys, indirect Compose profiles and ambiguous endpoint
resolution invalidate enumeration. A rejected bundle differs from a rejected exposure
selector and from an issued slice. See [counts](certificate-audit-summary.json).

**Extraction** Compose rendering produced resolved configuration. The Compose adapter uses
PyYAML, as does raw YAML enumeration. The Aspire adapter parses statements and references.
The inventory uses separate regular expressions on the same AppHost text. Both can
miss the same construct.

**Reconstruction** Authority.project filters frozen observations by family, artifact and
locator, then reuses canonicalization and fusion. It does not import inventory edges. A wrong
alias, profile type or locator convention can affect both projections.

**Enumeration** Authority.issue checks role metadata, recomputes the inventory and checks
locations. Service keys, project names, default bindings and allowed domains share
assumptions with extraction. Hashes authenticate inputs without proving their semantics.

**Evaluation** Coverage and ECAC share contract obligations. CompleteSlice checks scope and
relation identity. A narrower selector cannot establish wider absence. A disputed identity
leaves a gap while an undisputed witness can still prove presence.

**References** Earlier signed edits are author assessments. The supplementary checker
inspects raw line blocks and individual project variables without the inventory parser or
ECAC. It shares the artifacts, endpoint vocabulary, policy and interpretation of direct syntax.

An omitted relation in both observation and enumeration can yield a false absence with
no conflict. The additional synthetic test illustrates this limitation without assigning
it empirical weight. The [original controls](../../completeness-v1/certificate-controls.csv)
are replayed separately. No external human validation follows from internal agreement.
Trace windows cannot exhaust possible workloads. Static patterns cannot cover all paths,
dynamic calls or aliases. Published sockets alone cannot exhaust canonical exposures.
These boundaries preclude unrestricted structural, source or runtime closure.
""",
    )
    return counts


def mechanism(spec: Row, full: Row, patch: str, rules: str) -> tuple[str, str]:
    if full["detected"] == "True":
        return "DETECTED", "All edits and newly violated targets matched."
    if spec["removals"]:
        return "UNSUPPORTED_ABSENCE_REASONING", (
            "The source client remains visible."
            if not full["lost"]
            else "A lost observation supplies no structural absence proof."
        )
    if "EXPOSURE" in spec["types"]:
        return "UNSUPPORTED_EXPOSURE_MAPPING", "No exhaustive ingress, publication or port mapping."
    if "READS_FROM database" in spec["additions"] and "CALLS db" in full["additional"]:
        return (
            "RELATION_TYPE_MISMATCH",
            "DB_HOST maps to CALLS db. JDBC reads require READS_FROM database.",
        )
    if "TRIGGER" in patch or "x-archdrift-" in patch:
        return "RUNTIME_ACTIVATION_UNCONFIRMED", (
            "Source pattern misses the gated site. Execution of the call remains unconfirmed."
        )
    if not rules:
        return (
            "SOURCE_EXTRACTION_LIMITATION",
            "Origin outside scan roots. Messaging edit unobserved.",
        )
    if "KeyExistsAsync" in patch and rules == "dotnet-http":
        return (
            "SOURCE_EXTRACTION_LIMITATION",
            "HTTP rules omit Redis reads. A resource binding cannot establish a read.",
        )
    return "INSUFFICIENT_DIAGNOSTIC_EVIDENCE", "Available records do not identify a mechanism."


def diagnostics(
    out: Path, specs: dict[str, Row], records: Index, pairs: Index, views: Index
) -> Row:
    profiles = yaml.safe_load((ROOT / PROFILE).read_bytes())["subjects"]
    plans = by_id(E / "ground-truth-review.csv")
    gaps = index(
        [
            r
            for r in read(C / "evidence-gap-analysis.csv")
            if r["view"] == FULL
            and r["role"] == "mutant"
            and r["method"] == ECAC
            and r["intent"] == "STRUCTURAL"
        ],
        "mutation",
        "contract",
    )
    rows = []
    for m, s in sorted(specs.items()):
        full, src, run, dep = (views[m, v] for v in (FULL, "Source", "Runtime", "Deployment"))
        targets = s["violations"].split("|")
        rec = records[m, "mutant"]
        origin = (s["additions"] or s["removals"]).split()[0]
        roots = profiles[s["system"]]["non_runtime"]["source_static"]["source_roots"]
        rules = "|".join(p for r in roots if r["service_id"] == origin for p in r["rule_packs"])
        patch = (ROOT / s["patch"]).read_text(encoding="utf-8-sig")
        primary, why = mechanism(s, full, patch, rules)
        decisions = [pairs[FULL, m, "mutant", c][ECAC] for c in targets]
        for r in decisions:
            if r["verdict"] == UNK:
                check(gaps[m, r["contract"]]["reason"] == r["reason"], "Evidence gap mismatch")
        added = set(full["newly_violated"].split("|"))
        check(
            (primary == "DETECTED") == (set(targets) <= added and int(full["structural_fn"]) == 0),
            f"Paired criterion mismatch {m}",
        )
        rows.append(
            dict(
                system=s["system"],
                mutation=m,
                detected=full["detected"],
                primary=primary,
                diagnosis=why,
                expected=s["additions"] or "remove " + s["removals"],
                targets=s["violations"],
                newly_violated=full["newly_violated"],
                baseline_violations=full["pre_existing"],
                added=full["added"],
                lost=full["lost"],
                additional=full["additional"],
                target_decisions="|".join(r["verdict"] + " " + r["reason"] for r in decisions),
                confirmed=full["confirmed_declaration"],
                source_rules=rules,
                source_hit=src["detected"],
                source_added=src["added"],
                source_lost=src["lost"],
                source_new=src["newly_violated"],
                deployment_hit=dep["detected"],
                runtime_hit=run["detected"],
                runtime_added=run["added"],
                unavailable=full["unavailable"],
                unresolved_source=rec["unresolved"],
                acquisition=rec["source_acquisition"],
                execution=rec["execution"],
                patch=s["patch"],
                limits=plans[m]["limits"],
            )
        )
    hits = [r for r in rows if r["detected"] == "True"]
    confirmed = sum(r["confirmed"] == "True" for r in hits)
    failures = Counter(r["primary"] for r in rows if r["detected"] == "False")
    table(out / "mutation-diagnostics.csv", rows)
    table(
        out / "failure-taxonomy.csv",
        [
            dict(
                primary=k,
                count=n,
                mutations="|".join(r["mutation"] for r in rows if r["primary"] == k),
            )
            for k, n in sorted(failures.items())
        ],
    )
    write(
        out / "mutation-failure-analysis.md",
        f"""# Full structural paired endpoint

{len(hits)}/{len(rows)} mutations met every edit and newly violated target.
Descriptor changes confirm {confirmed} introductions within the compared declarations.
Causal introduction remains uncertain for the other {len(hits) - confirmed} hits.
[Diagnostics](mutation-diagnostics.csv) retain incidental changes and unresolved scans.

[Primary categories](failure-taxonomy.csv) use the first applicable condition after a miss.
Required removal precedes exposure, then an observed incompatible database identity,
a gated site, absent scan roots, unsupported Redis access and finally insufficient evidence.
These are retrospective explanations. Multiple contributing limitations can coexist.

- AS-M07 and TS-M06 lose an observed relation. Structural absence remains unknown.
  ES-M06 retains a potential client. Only the explicit declaration removals are certified.
  See [role witnesses](../../completeness-v1/removal-witnesses.json).
- Gated M04 calls use a gRPC channel, direct HTTP client and a named URL constant,
  respectively. The selected registration and literal rules miss these forms.
  A trace without the edit cannot distinguish an inactive path from missing telemetry.
- AS-M10 and ES-M10 originate outside the selected source roots. ES-M07 and ES-M08
  use Redis key checks beyond HTTP patterns. TS-M07 and TS-M08 add CALLS db, with
  both a relation and an identity mismatch relative to READS_FROM database.
- Source alone detects {sum(r["source_hit"] == "True" for r in rows)}/{len(rows)}.
  AS-M03 adds the matching client. AS-M07 loses source support without proving removal.
  AS-M02 has an unresolved source endpoint. Imported addresses may assist resolution.
  Restricting support to source does not make resolution independent of configuration.
  Empty unavailable fields mean that inputs existed. Missing edits do not imply inactivity.
""",
    )
    return dict(
        total=len(rows),
        hits=len(hits),
        confirmed=confirmed,
        uncertain=len(hits) - confirmed,
        misses=sum(failures.values()),
        failures=failures,
    )


def ablations(specs: dict[str, Row]) -> Index:
    views = index(
        [r for r in read(E / "ablations.csv") if r["profile"] == EXPANDED and r["method"] == ECAC],
        "mutation",
        "view",
    )
    for row in read(E / "metrics.csv"):
        if (row["method"], row["profile"], row["scope"]) != (ECAC, EXPANDED, "all"):
            continue
        group = [views[m, row["view"]] for m in specs]
        check(
            all(not r["unavailable"] for r in group)
            and sum(r["detected"] == "True" for r in group) == int(row["detected"]),
            f"View mismatch {row['view']}",
        )
    return views


def statistical(out: Path, specs: dict[str, Row], pairs: Index, views: Index, decl: Row) -> Row:
    blocks: dict[str, list[Row]] = {}
    for (_, view), row in sorted(views.items()):
        fields = (
            "incorrect_satisfactions",
            "expected_violations",
            "false_positive",
            "expected_satisfactions",
            "true_positive",
            "definitive",
            "total",
        )
        blocks.setdefault(view, []).append(
            dict(
                mutation=row["mutation"],
                system=row["system"],
                unavailable=row["unavailable"],
                detected=int(row["detected"] == "True"),
                **{k: int(row[k]) for k in fields},
            )
        )
    for method in (NAIVE, WITNESS):
        blocks[method] = []
        for m, spec in sorted(specs.items()):
            data = [
                g[method]
                for (view, mid, role, _), g in pairs.items()
                if view == FULL and mid == m and role == "mutant"
            ]
            new = {
                r["contract"]
                for r in data
                if r["verdict"] == VIOL
                and pairs[FULL, m, "baseline", r["contract"]][method]["verdict"] != VIOL
            }
            hit = (
                set(spec["violations"].split("|")) <= new
                and int(views[m, FULL]["structural_fn"]) == 0
            )
            blocks[method].append(
                dict(
                    mutation=m,
                    system=spec["system"],
                    unavailable="",
                    detected=int(hit),
                    **score(data),
                )
            )
    blocks[ECAC] = blocks[FULL]
    deployment, runtime, both = "Deployment", "Runtime", "Deployment+Runtime"
    systems = sorted({s["system"] for s in specs.values()})
    rows, by_system = [], []
    published = read(E / "paired-comparisons.csv")
    for left, right in [
        (deployment, runtime),
        (deployment, both),
        (runtime, both),
        (both, FULL),
        (NAIVE, ECAC),
        (WITNESS, ECAC),
    ]:
        result = paired(blocks[left], blocks[right])
        check(result["matched"] == len(specs), "Incomplete paired sensitivity")
        source = [
            r
            for r in published
            if r["profile"] == EXPANDED
            and r["left"] == left
            and r["right"] == right
            and (r["method"] == ECAC or r["view"] == FULL)
        ]
        if source:
            [original] = source
            check(all(original[k] == str(v) for k, v in result.items()), "Archived pair mismatch")
        else:
            for k in ("exact_system_flip_p", "assignments", "extreme"):
                result.pop(k)
        for sys in systems:
            by_system.append(
                dict(
                    left=left,
                    right=right,
                    system=sys,
                    within_system=result.pop("effect_" + sys),
                    leave_one_out=result.pop("without_" + sys),
                )
            )
        rows.append(
            dict(
                unit="mutation",
                left=left,
                right=right,
                difference_pp=100 * result["risk_difference"],
                **result,
            )
        )
    for unit in ("assessments", "contexts"):
        count = decl[unit]
        rows.append(
            dict(
                unit=unit,
                left=ECAC,
                right=CLOSED,
                matched=count["total"],
                left_decided=count["before"],
                right_decided=count["after"],
                difference_pp=100 * (count["after"] - count["before"]) / count["total"],
            )
        )
    table(out / "statistical-sensitivity.csv", rows)
    table(out / "system-sensitivity.csv", by_system)
    retention = {}
    raw = read(E / "robustness.csv")
    for row in read(E / "robustness-summary.csv"):
        if row["view"] == FULL and row["method"] == ECAC:
            rate = row["retention"]
            hits = [
                int(r["detected"])
                for r in raw
                if r["view"] == FULL and r["method"] == ECAC and r["retention"] == rate
            ]
            band = [int(row["detected_min"]), int(row["detected_max"])]
            check(
                len(hits) == int(row["conditions"]) and band == [min(hits), max(hits)],
                f"Retention mismatch {rate}",
            )
            retention[rate] = band
    view_hits = {v: sum(r["detected"] for r in blocks[v]) for v in sorted({v for _, v in views})}
    write(
        out / "statistical-summary.md",
        f"""# Dependence and sensitivity

[Paired differences](statistical-sensitivity.csv) subtract left from right.
Mutation rows compare joint detection, using ECAC for view contrasts and full evidence
for methods. Fractions use the matched denominator. The pp column gives percentage points.
The last two rows compare bounded decision coverage. These are dependent policy checks.
Their intervals and sign tests are unavailable. The overlap in roles prevents independent
trial inference. No execution attempts, repeated views or controls expand the sample.

Whole-system bootstrap endpoints use the archived empirical inverse CDF procedure
with three systems. [Within-system and leave-one-out effects](system-sensitivity.csv)
are descriptive. Sign flips appear only for contrasts present in the earlier paired
table. Degenerate intervals or a small number of assignments cannot support precise
population inference. Shared baselines and repeated contracts remain clustered.

Paired hits out of {len(specs)} by [view](../../evaluation-v1/ablations.csv) were
{", ".join(f"{v} {n}" for v, n in view_hits.items())}.
Full-view ECAC ranges under [trace retention](../../evaluation-v1/robustness-summary.csv)
were {", ".join(f"{p}% kept {lo}–{hi}" for p, (lo, hi) in retention.items())}.
Masks reuse frozen traces. These ranges reflect sensitivity to observation loss.
""",
    )
    return dict(
        views=view_hits,
        retention=retention,
        contrasts=[
            {
                k: r[k]
                for k in (
                    "unit",
                    "left",
                    "right",
                    "matched",
                    "difference_pp",
                    "difference_lo",
                    "difference_hi",
                )
                if k in r
            }
            for r in rows
        ],
    )
