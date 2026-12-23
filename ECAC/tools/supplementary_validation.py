"""Preserve initial votes, private human records and direct descriptor checks separately."""

import csv
import json
import re
import shutil
from collections import Counter
from pathlib import Path

import yaml
from completeness_evaluation import CLOSED, read
from completeness_pins import DESIGN, EVIDENCE, PRIOR, REPORT, ROOT
from completeness_review import OPTIONS, TEMPLATE, agreement
from report_evaluation import write
from supplementary_artifacts import check, context, direct_check

from archdrift.experiments.corpus import PROFILE
from archdrift.experiments.evaluation import ROLES, Row
from archdrift.experiments.evaluation_replay import document, table
from archdrift.model.contract import load_contract_document
from archdrift.model.mutation import load_mutation_oracle

E = ROOT / PRIOR
C = ROOT / REPORT
H = C.parent / "expert-validation-v1"
SAT, VIOL, UNK = "SATISFIED", "VIOLATED", "UNKNOWN"
AUTO = "AUTOMATED_ARTIFACT_CHECK"
AUTHOR = "EXISTING_AUTHOR_LABEL"
HUMAN = ("AUTHOR_REVIEW", "INDEPENDENT_HUMAN_REVIEW")
KEY = ("mutation", "role", "contract")
type Index = dict[tuple[str, ...], Row]


def index(rows: list[Row], *fields: str) -> Index:
    result = {}
    for r in rows:
        key = tuple(r[k] for k in fields)
        check(all(key) and key not in result, f"Blank or duplicate {fields} {key}")
        result[key] = r
    return result


def by_id(path: Path, field: str = "mutation") -> dict[str, Row]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        check(field in headers and len(set(headers)) == len(headers), f"Invalid headers in {path}")
        rows: list[Row] = list(reader)
        check(all(None not in r and None not in r.values() for r in rows), f"Malformed {path}")
    return {k[0]: v for k, v in index(rows, field).items()}


def catalog() -> dict[str, Row]:
    specs = by_id(E / "mutation-catalog.csv")
    policies = {
        path: {
            c.id: c.model_dump(mode="json", exclude_none=True)
            for c in load_contract_document(ROOT / path).contracts
        }
        for path in sorted({s["contracts"] for s in specs.values()})
    }
    for m, spec in specs.items():
        oracle = load_mutation_oracle(ROOT / spec["oracle"])
        spec["policies"] = policies[spec["contracts"]]
        check(
            (m, spec["system"]) == (oracle.mutation_id, oracle.system_id)
            and set(spec["violations"].split("|")) == set(oracle.expected_violated_contracts)
            and set(oracle.expected_violated_contracts) <= spec["policies"].keys(),
            f"Unmatched mutation targets {m}",
        )
    return specs


def submitted(path: Path | None, ids: set[str], *, designs: bool = False) -> dict[str, Row]:
    if path is None:
        return {}
    data = by_id(path, "mutation" if designs else "validation_id")
    check(data.keys() == ids, f"Missing or unknown review IDs {sorted(ids ^ data.keys())}")
    for key, r in data.items():
        if designs:
            check(
                r.get("final_decision") in OPTIONS
                and bool(r.get("adjudication_reason", "").strip())
                and r.get("target_expectation") in {"unchanged", SAT, VIOL, "UNRESOLVED"},
                f"Invalid or missing adjudication for {key}",
            )
        else:
            check(
                r.get("decision") in {SAT, VIOL, "UNRESOLVED"}
                and r.get("source") in HUMAN
                and bool(r.get("rationale", "").strip()),
                f"Incomplete human finding for {key}",
            )
    return data


def expert(
    out: Path, specs: dict[str, Row], records: Index, adjudication: Path | None
) -> tuple[Row, dict[str, str]]:
    votes = []
    for name in ("a", "b"):
        responses = by_id(H / f"reviewer-{name}.csv")
        check(responses.keys() == specs.keys(), "Incomplete initial submissions")
        votes.append({m: r["reviewer_decision"] for m, r in responses.items()})
    a, b = votes
    stats = agreement(a, b, set(specs))
    check(
        stats == json.loads((H / "reviewer-agreement.json").read_bytes()), "Initial agreement drift"
    )
    pairs = Counter(zip((a[m] for m in specs), (b[m] for m in specs), strict=True))
    summary = json.loads((H / "summary.json").read_bytes())
    check(
        pairs
        == Counter(
            {
                (i, j): n
                for i, row in summary["initial_decisions_r1_by_r2"].items()
                for j, n in row.items()
            }
        ),
        "Review matrix mismatch",
    )
    previous = by_id(H / "adjudication.csv")
    issues = by_id(H / "decisions.csv")
    template = by_id(C / TEMPLATE)
    check(
        previous.keys() == issues.keys() == template.keys() == specs.keys(),
        "Review roster mismatch",
    )
    tasks = []
    ids = {m for m in specs if (a[m], b[m]) != ("accept", "accept")}
    final = submitted(adjudication, ids, designs=True)
    for m, s in sorted(specs.items()):
        old, issue = previous[m], issues[m]
        check(
            (a[m], b[m], str(a[m] == b[m]))
            == (old["reviewer_a"], old["reviewer_b"], old["agreement"])
            and not old["final_decision"]
            and not old["adjudication_reason"]
            and issue["decision"] == (a[m] if a[m] == b[m] else "")
            and issue["targets"] == template[m]["targets"] == s["violations"],
            f"Review mismatch {m}",
        )
        if m not in ids:
            continue
        rec = records[m, "mutant"]
        activation = issue["clarification_type"] == "activation"
        patch = (ROOT / s["patch"]).read_text(encoding="utf8").splitlines()
        anchors = [
            f"L{i} {v}"
            for i, line in enumerate(patch, 1)
            if line.startswith("+")
            for v in re.findall(
                r"x-archdrift-[\w-]+|ARCHDRIFT_\w+_TRIGGER|"
                r"[A-Z_]+_ADDR|WithReference\(\w+\)",
                line,
            )
        ]
        check(bool(anchors), f"Missing patch anchor {m}")
        action = (
            "activation-condition clarification"
            if activation
            else "declaration-scope clarification"
        )
        advice = (
            "Document the gate and endpoint separately. Require a matching request or event "
            "before claiming activation."
            if activation
            else "Limit the claim to the explicit binding. Require separate evidence of use."
        )
        if not activation and issue["proposed_intent"] != "DECLARED":
            action = "architectural intent clarification"
            advice += " Assess DECLARED separately from the original structural target."
        tasks.append(
            dict(
                mutation=m,
                reviewer_a=a[m],
                reviewer_b=b[m],
                initial=issue["decision_basis"],
                oracle=s["oracle"],
                patch=s["patch"],
                contracts=s["contracts"],
                edit=s["additions"] or s["removals"],
                targets=s["violations"],
                proposed_intent=issue["proposed_intent"],
                issue_summary=issue["clarification"],
                patch_anchors=" | ".join(dict.fromkeys(anchors)),
                source_acquisition=rec["source_acquisition"],
                execution=rec["execution"],
                workload_verified=rec["workload_verified"],
                unresolved_source=rec["unresolved"],
                action=action,
                recommendation=advice,
                final_decision="",
                adjudication_reason="",
                target_expectation="",
            )
        )
    table(out / "adjudication-preparation.csv", tasks)
    both = pairs["accept", "accept"]
    outcomes = Counter(r["final_decision"] for r in final.values())
    changes = {
        m: r["target_expectation"]
        for m, r in final.items()
        if r["target_expectation"] != "unchanged"
    }
    stats.update(
        jointly_accepted=both,
        joint_revisions=pairs["revise", "revise"],
        action_cases=len(ids),
        pending=sorted(ids - final.keys()),
        adjudicated=len(final),
        adjudication_counts=outcomes,
        acceptances_after_adjudication=outcomes["accept"] if final else None,
        final_accepted=both + outcomes["accept"] if final and not outcomes["revise"] else None,
        further_revisions=sorted(m for m, r in final.items() if r["final_decision"] == "revise"),
        changed_expectations=sorted(changes),
    )
    document(out / "expert-review-summary.json", stats)
    write(
        out / "expert-validation.md",
        f"""# Design assessment

The two initial ratings matched on {stats["matches"]}/{stats["eligible"]} designs
({stats["percent_agreement"]:.2f}%, unweighted Cohen’s κ = {stats["kappa"]:.4f}).
Both accepted {both} and both requested revision on {stats["joint_revisions"]}.
The initial splits were {", ".join(stats["disagreements"])}. Confidence was unweighted.
Reviewers saw the proposed expectations. The records cannot establish independence.

The earlier pending notice predates [the public ratings](../../expert-validation-v1/README.md).
Free text remains private. The issue summaries come from decisions.csv. Patch anchors
are automated findings. Recommendations are technical proposals. A verified workload
alone cannot demonstrate activation. Design votes supply no declaration accuracy labels.

[Preparation](adjudication-preparation.csv) always preserves a blank form for the {len(ids)}
action cases. Imported adjudications cover {len(final)}. See [status](expert-review-summary.json)
for outstanding IDs and revisions. Final acceptance remains unavailable while decisions
or revisions are outstanding. The original structural targets remain fixed in the primary analysis.
""",
    )
    return stats, changes


def packet(path: Path, tasks: list[Row], mapping: list[Row], preparation: Path) -> None:
    path.mkdir(parents=True, exist_ok=False)
    blind = path / "blind"
    blind.mkdir()
    shutil.copyfile(preparation, path / "adjudication.csv")
    table(path / "private-mapping.csv", mapping)
    prompts = []
    for item in tasks:
        artifact = Path(item["artifact"])
        folder = EVIDENCE / item["system"]
        preimage = folder / "baseline" / artifact.name
        for p in {
            artifact,
            preimage,
            folder / "LICENSE",
            *(folder / k for k in json.loads(item["companions"])),
        }:
            dest = blind / p.relative_to(EVIDENCE)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copyfile(ROOT / p, dest)
        if artifact != preimage:
            patch = ROOT / "mutations/patches" / item["system"] / (artifact.parent.name + ".patch")
            [section] = [
                s
                for s in patch.read_text(encoding="utf8").split("diff --git ")[1:]
                if s.splitlines()[0].endswith(" b/" + item["descriptor"])
            ]
            target = blind / artifact.relative_to(EVIDENCE).with_suffix(".patch")
            if not target.exists():
                write(target, "diff --git " + section)
        prompts.append(
            dict(
                validation_id=item["validation_id"],
                system=item["system"],
                revision=item["revision"],
                contract=item["query"],
                artifact=artifact.relative_to(EVIDENCE).as_posix(),
                sha256=item["sha256"],
                location=" | ".join(re.findall(r"L\d+-\d+", item["location"])),
                decision="",
                rationale="",
                source="",
            )
        )
    table(blind / "assessments.csv", prompts)
    write(
        blind / "README.md",
        """# Review of explicit declarations

Use only this directory. Assess the specified artifact at the supplied revision.
The baseline file provides context. A sibling .patch gives descriptor changes where
applicable. Identical bytes with no descriptor change require one assessment.
Read the complete relevant service block or project initializer. Check each endpoint.
Line ranges are navigation aids. Report ambiguity even if the query appears plausible.

- For Compose CALLS, use only the target service's uppercase name with hyphens replaced
  by underscores and the suffix _ADDR. Verify an explicit host and port or an import
  under the supplied address defaults. Inspect the overlay for overrides.
- DISCOVERS_VIA requires an explicit REGISTRY_HOST naming the registry.
- For AppHost CALLS, inspect direct unconditional WithReference calls to another
  AddProject variable. Exclude infrastructure, callbacks, environment URLs and helper code.
- Required relations must be present and forbidden ones absent. Mediation requires both
  named legs and excludes a direct bypass when forbid_direct is true. Limit absence to
  this syntax. Ignore runtime behavior and unrelated source changes.

Complete decision with SATISFIED, VIOLATED or UNRESOLVED. Give a rationale with locations
and use AUTHOR_REVIEW or INDEPENDENT_HUMAN_REVIEW according to actual role.
Disclose conflicts and prior exposure privately. Return the complete CSV to the coordinator.
""",
    )


def counts(rows: list[Row]) -> Row:
    return dict(
        total=len(rows),
        before=sum(r["before"] != UNK for r in rows),
        after=sum(r["after"] != UNK for r in rows),
        to_satisfied=sum(r["before"] == UNK and r["after"] == SAT for r in rows),
        to_violated=sum(r["before"] == UNK and r["after"] == VIOL for r in rows),
    )


def validation_counts(rows: list[Row]) -> Row:
    results: Row = {}
    for source in (AUTHOR, AUTO, *HUMAN, "UNRESOLVED"):
        selected = [r for r in rows if r["validation_source"] == source]
        distinct = {r["validation_id"]: r for r in selected}
        results[source] = {
            weight: dict(
                total=len(part),
                consistent=sum(r["status"] == "consistent" for r in part),
                inconsistent=sum(r["status"] == "inconsistent" for r in part),
                unresolved=sum(r["status"] == "unresolved" for r in part),
            )
            for weight, part in (("assessments", selected), ("contexts", list(distinct.values())))
        }
    return results


def declarations(
    out: Path, specs: dict[str, Row], records: Index, review: Path | None, workspace: Path | None
) -> tuple[Row, Index]:
    profiles = yaml.safe_load((ROOT / PROFILE).read_bytes())["subjects"]
    bindings = json.loads((ROOT / EVIDENCE / "bindings.json").read_bytes())
    reviews = yaml.safe_load((ROOT / DESIGN / "declaration-review.yaml").read_bytes())
    eligible = index(
        [r for r in read(C / "scope-eligibility.csv") if r["eligible"] == "True"], *KEY
    )
    contexts: dict[str, Row] = {}
    mapping = []
    for m, role, cid in sorted(eligible):
        spec, rec = specs[m], records[m, role]
        contract = spec["policies"][cid]
        profile = profiles[spec["system"]]
        item = context(spec, rec, contract, profile, bindings)
        uid = item["validation_id"]
        if uid not in contexts:
            expected, location = direct_check(item, profile["scope"]["node_types"])
            contexts[uid] = dict(item, location=location, artifact_finding=expected)
        else:
            check(all(contexts[uid][k] == v for k, v in item.items()), "Context hash collision")
        prior = reviews.get(m, {})
        label = ""
        if prior.get("contract") == cid:
            check(
                prior["edit"] in (ROOT / spec["patch"]).read_text(encoding="utf8").splitlines()
                and prior["required"] == bool(spec["removals"]),
                f"Invalid review anchor {m}",
            )
            label = SAT if role == "baseline" else VIOL
        mapping.append(
            dict(
                validation_id=uid,
                mutation=m,
                role=role,
                contract=cid,
                acquisition=rec["source_acquisition"],
                snapshot=rec["snapshot"],
                patch=spec["patch"],
                existing_label=label,
            )
        )
    # Only now attach archived predictions. Identical contexts must reconcile before aggregation.
    frozen = index(
        [
            r
            for r in read(C / "verdict-transitions.csv")
            if r["view"] == "Bounded" and r["method"] == CLOSED
        ],
        *KEY,
    )
    check(frozen.keys() == eligible.keys(), "Incomplete declaration transitions")
    unique: dict[str, Row] = {}
    for entry in mapping:
        prior_row = frozen[tuple(entry[k] for k in KEY)]
        check(prior_row["label"] == entry["existing_label"], "Patch label mismatch")
        entry.update({k: prior_row[k] for k in ("scope", "before", "after", "changed")})
        uid = entry["validation_id"]
        earlier = unique.setdefault(uid, entry)
        check(
            all(earlier[k] == entry[k] for k in ("before", "after", "changed"))
            and (entry["changed"] == "True") == (entry["before"] != entry["after"]),
            f"Inconsistent transition {uid}",
        )
    changes = [r for r in mapping if r["changed"] == "True"]
    unlabelled = [r for r in changes if not r["existing_label"]]
    ids = {r["validation_id"] for r in unlabelled}
    human = submitted(review, ids)
    findings = []
    for r in changes:
        uid = r["validation_id"]
        item = contexts[uid]
        evidence = (
            [(AUTHOR, r["existing_label"])]
            if r["existing_label"]
            else [(AUTO, item["artifact_finding"])]
        )
        if uid in human and not r["existing_label"]:
            evidence.append((human[uid]["source"], human[uid]["decision"]))
        for source, value in evidence:
            known = value in (SAT, VIOL)
            findings.append(
                dict(
                    validation_id=uid,
                    mutation=r["mutation"],
                    role=r["role"],
                    contract=r["contract"],
                    type=item["type"],
                    system=item["system"],
                    validation_source=source if known or source in HUMAN else "UNRESOLVED",
                    expected=value if known else "",
                    after=r["after"],
                    status=("consistent" if value == r["after"] else "inconsistent")
                    if known
                    else "unresolved",
                    review_required=not r["existing_label"]
                    and human.get(uid, {}).get("decision") not in (SAT, VIOL),
                    basis="signed patch review"
                    if source == AUTHOR
                    else "direct text"
                    if source == AUTO
                    else "private submission",
                    limitation="pinned declaration projection only",
                )
            )
    tasks = [contexts[i] for i in sorted(ids)]
    if workspace:
        packet(workspace, tasks, unlabelled, out / "adjudication-preparation.csv")
    table(out / "declaration-contexts.csv", [contexts[i] for i in sorted(contexts)])
    table(out / "declaration-context-mapping.csv", mapping)
    table(out / "declaration-validation.csv", findings)
    resolved = {
        r["validation_id"] for r in findings if r["expected"] and r["validation_source"] != AUTHOR
    }
    unresolved = [r for r in unlabelled if r["validation_id"] not in resolved]
    role_counts = {}
    for role in ROLES:
        group = [r for r in mapping if r["role"] == role]
        role_counts[role] = dict(counts(group), contexts=len({r["validation_id"] for r in group}))
        [impact] = [
            r
            for r in read(C / "completeness-impact.csv")
            if r["role"] == role
            and r["view"] == "Bounded"
            and r["method"] == CLOSED
            and r["population"] == "all"
        ]
        metrics = counts(group)
        check(
            all(int(impact[k]) == metrics[k] for k in ("total", "before", "after"))
            and metrics["to_satisfied"] == int(impact["unknown_to_sat"])
            and metrics["to_violated"] == int(impact["unknown_to_viol"]),
            "Impact totals disagree",
        )
    summary = dict(
        assessments=counts(mapping),
        contexts=counts(list(unique.values())),
        roles=role_counts,
        transitions=len(changes),
        previously_unlabelled=len(unlabelled),
        review_contexts=len(ids),
        human_submissions=len(human),
        pending_human_contexts=sum(
            human.get(i, {}).get("decision") not in (SAT, VIOL) for i in ids
        ),
        unresolved=len(unresolved),
        unresolved_contexts=len(ids - resolved),
        overlapping_contexts=len(
            ids & {r["validation_id"] for r in changes if r["existing_label"]}
        ),
        sources=validation_counts(findings),
    )
    document(out / "declaration-validation-summary.json", summary)
    write(
        out / "declaration-validation.md",
        f"""# Validation of bounded decisions

[All {len(mapping)} assessments](declaration-context-mapping.csv) map to
[{len(contexts)} distinct queries](declaration-contexts.csv). Identity includes the system,
revision, exact descriptor bytes, companion inputs, acquisition profile and identity domain,
direct language, intent and normalized contract including selectors, exclusions and endpoints.
Role, observation IDs and unrelated source patches remain in the mapping. Identical
descriptor bytes under the same configuration pose the same syntactic question.
Different descriptors remain distinct even if only unrelated services changed.
Baseline and mutant context counts overlap when a patch leaves the descriptor unchanged.

The {len(changes)} transitions include {len(changes) - len(unlabelled)} signed patch labels.
The other {len(unlabelled)} rows reduce to {len(ids)} review tasks. Source-specific context
counts overlap on {summary["overlapping_contexts"]} queries. Prior labels stay attached to
their original pairs. The [findings](declaration-validation.csv) keep additional human
records separate even in the event of disagreement. There are {len(unresolved)} rows
without any applicable reference and {summary["pending_human_contexts"]} contexts awaiting
a definitive human response. Existing human design ratings are outside this population.

The direct check replays descriptor hunks against preimages and scans the pinned text
before joining verdicts. It inspects explicit service environment blocks, imported defaults,
overlay overrides, registry hosts and direct project reference arguments. Mediation checks
both required legs and the prohibited bypass. Unsupported syntax leaves a blank finding.
The check shares the archived artifacts, policy and identifier assumptions. Its scope
excludes alternate environments, helper behavior, actual calls and global absence.
Automated consistency does not establish independent accuracy. The blind packet omits
predictions and issue summaries. Reviewer independence requires external confirmation.
""",
    )
    return summary, index(mapping, *KEY)
