"""Post-hoc comparison only. No import from this module during checking."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from .execution import count, csv_bytes, verified
from .manifest import BASE, LOCK, PROFILE, contract, encode, freeze, load, require, sha, yaml_file
from .models import Row, Verdict

METHODS = {"ECAC": "without", "ECAC with certificates": "with"}
RATERS = ("iedc", "without", "with")
PAIRS = (("without", "iedc"), ("with", "iedc"), ("without", "with"))
TABLE = "intent-aware-decisions.csv"
MAPPING = "validation/declaration-context-mapping.csv"
KEYS = [
    "assessment_id",
    "query_id",
    "study_query_id",
    "subject_system",
    "mutation_id",
    "role",
    "contract_id",
    "revision",
    "descriptor_sha256",
    "scope_identifier",
    "ecac_scope",
    "status",
]


def read_table(folder: Path, manifest: Row, name: str) -> bytes:
    raw = (folder / name).read_bytes()
    require(sha(raw) == manifest["artifacts_sha256"][name], "Archive hash mismatch " + name)
    return raw


def index(raw: bytes, mapping: bool = False) -> dict[str, list[Row]]:
    result: dict[str, list[Row]] = defaultdict(list)
    fields = (
        ("scope", "acquisition", "validation_id")
        if mapping
        else ("scope", "system", "type", "method", "verdict")
    )
    for r in csv.DictReader(raw.decode("utf-8-sig").splitlines()):
        if not mapping and (
            r["view"] != "Bounded"
            or r["intent"] != "DECLARED"
            or r["eligible"] != "True"
            or r["method"] not in METHODS
        ):
            continue
        key = "/".join((r["mutation"], r["role"], r["contract"]))
        result[key].append({k: r[k] for k in fields})
    return result


def compatibility(
    q: Row, p: Row, link: Row, decisions: list[Row], archive: Path, pins: Row
) -> None:
    require(link["acquisition"] == q["acquisition_path"], "Acquisition mismatch")
    require(
        len(decisions) == len(METHODS) and {r["method"] for r in decisions} == METHODS.keys(),
        "Missing or duplicate method",
    )
    for r in decisions:
        require(
            r["system"] == q["subject_system"] and r["type"] == q["contract_type"],
            "Subject or contract type mismatch",
        )
        require(
            r["scope"] == link["scope"] and r["scope"].startswith("declarations-v1-"),
            "Declaration scope mismatch",
        )
        require(r["verdict"] in set(Verdict), "Unknown verdict vocabulary")

    def checked(name: str) -> bytes:
        raw = (archive / name).read_bytes()
        require(sha(raw) == pins[name], "Unverified archive input " + name)
        return raw

    checked(LOCK)
    checked(PROFILE)
    system = q["subject_system"]
    types = yaml_file(archive / PROFILE)["subjects"][system]["scope"]["node_types"]
    require(
        p["services"] == sorted(n for n, t in types.items() if t == "SERVICE")
        and p["registries"] == sorted(n for n, t in types.items() if t == "REGISTRY")
        and not p["aliases"],
        "Service identity mismatch",
    )
    lock = {s["id"]: s["commit"] for s in yaml_file(archive / LOCK)["subjects"]}
    acq = json.loads(checked(q["acquisition_path"]))
    expected = "baseline" if q["role"] == "baseline" else q["mutation_id"]
    require(
        acq["variant"] == expected
        and acq["system_id"] == system
        and acq["commit"] == lock[system] == q["revision"]
        and acq["descriptor"] == p["original_path"],
        "Variant or revision mismatch",
    )
    bindings = json.loads(checked(BASE + "/bindings.json"))
    require(
        BASE + "/" + bindings[link["acquisition"]] == q["descriptor_path"]
        and sha(checked(q["descriptor_path"]))
        == q["descriptor_sha256"]
        == acq["descriptor_sha256"],
        "Descriptor mismatch",
    )
    if q["patch_path"]:
        require(
            sha(checked(q["patch_path"])) == q["patch_sha256"] == acq["patch_sha256"],
            "Patch mismatch",
        )
    require(sha(checked(q["contract_path"])) == q["contract_sha256"], "Contract document mismatch")
    originals = yaml_file(archive / q["contract_path"])["contracts"]
    predicates = [contract(c) for c in originals if c["id"] == q["contract_id"]]
    require(
        len(predicates) == 1 and all(q[k] == v for k, v in predicates[0].items()),
        "Contract predicate mismatch",
    )
    companions = {}
    if system == "astronomy-shop":
        defaults = json.loads(checked(BASE + "/" + system + "/address-defaults.json"))
        overlay = BASE + "/" + system + "/compose.full.yaml"
        companions = {
            "subjects/astronomy-shop/.env": defaults["upstream_env_sha256"],
            overlay: sha(checked(overlay)),
        }
    require(companions == q["companion_artifact_sha256"], "Companion mismatch")
    scope = {
        "astronomy-shop": "direct-compose-imports-v1",
        "eshop": "direct-aspire-initializers-v1",
        "teastore": "default-compose-registry-address-v1",
    }
    require(q["declaration_profile"] == scope[system], "Unsupported declaration profile")


def match(
    data: Row,
    rows: list[Row],
    archive: Path,
    pins: Row,
    ecac: dict[str, list[Row]],
    links: dict[str, list[Row]],
) -> tuple[list[Row], list[Row]]:
    iedc = {r["assessment_id"]: r for r in rows}
    queries = {q["assessment_id"]: q for q in data["assessments"]}
    pairs, unmatched = [], []
    for key in sorted(queries.keys() | ecac.keys() | links.keys()):
        try:
            require(key in iedc, "No independent assessment")
            require(len(links.get(key, [])) == 1, "Missing or duplicate scope mapping")
            link = links[key][0]
            q = queries[key]
            records = ecac.get(key, [])
            compatibility(q, data["profiles"][q["subject_system"]], link, records, archive, pins)
            r = iedc[key]
            pair = {k: r[k] for k in KEYS if k in r}
            pair.update(
                iedc=r["verdict"], ecac_scope=link["scope"], study_query_id=link["validation_id"]
            )
            pair.update({METHODS[d["method"]]: d["verdict"] for d in records})
            pairs.append(pair)
        except (ValueError, OSError, KeyError) as exc:
            unmatched.append(
                {
                    "assessment_id": key,
                    "reason": str(exc),
                    "iedc_rows": int(key in iedc),
                    "ecac_rows": len(ecac.get(key, [])),
                    "mapping_rows": len(links.get(key, [])),
                }
            )
    return pairs, unmatched


def distinct(pairs: list[Row]) -> tuple[list[Row], list[str]]:
    groups: dict[str, list[Row]] = defaultdict(list)
    reverse: dict[str, set[str]] = defaultdict(set)
    for pair in pairs:
        groups[pair["query_id"]].append(pair)
        reverse[pair["study_query_id"]].add(pair["query_id"])
    unique, conflicts = [], []
    for query, repeated in sorted(groups.items()):
        study = {r["study_query_id"] for r in repeated}
        if len(study) != 1 or len(reverse[repeated[0]["study_query_id"]]) != 1:
            conflicts.append(query + " non-bijective query grouping")
        elif any(len({r[k] for r in repeated}) != 1 for k in (*RATERS, "status")):
            conflicts.append(query + " inconsistent repeated ratings or inspection status")
        else:
            unique.append(repeated[0])
    return unique, conflicts


def ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 8) if denominator else None


def agreement(rows: list[Row], a: str, b: str, deduplicated: bool) -> Row:
    n = len(rows)
    joint = [r for r in rows if Verdict.UNKNOWN not in (r[a], r[b])]
    same = sum(r[a] == r[b] for r in rows)
    joint_same = sum(r[a] == r[b] for r in joint)
    both_unknown = same - joint_same
    left, right = count(rows, a), count(rows, b)
    chance = sum(left[v] * right[v] for v in Verdict)
    kappa = None
    if deduplicated and all(sum(c > 0 for c in dist.values()) >= 2 for dist in (left, right)):
        kappa = ratio(n * same - chance, n * n - chance)
    return {
        "exact": same,
        "exact_rate": ratio(same, n),
        "jointly_definitive": len(joint),
        "joint_agreement": joint_same,
        "joint_rate": ratio(joint_same, len(joint)),
        "definitive_disagreements": len(joint) - joint_same,
        "only_" + a: right[Verdict.UNKNOWN] - both_unknown,
        "only_" + b: left[Verdict.UNKNOWN] - both_unknown,
        "both_unknown": both_unknown,
        "descriptive_kappa": kappa,
    }


def summarize(rows: list[Row], deduplicated: bool) -> Row:
    n = len(rows)
    complete = sum(r["status"] == "COMPLETE" for r in rows)
    stats: Row = {
        "n": n,
        "distinct_queries": len({r["query_id"] for r in rows}),
        "supported_inputs": complete,
        "input_coverage": ratio(complete, n),
    }
    for method in RATERS:
        counts = count(rows, method)
        definitive = n - counts[Verdict.UNKNOWN]
        stats[method] = {**counts, "definitive": definitive, "coverage": ratio(definitive, n)}
    for a, b in PAIRS:
        stats[a + "_vs_" + b] = agreement(rows, a, b, deduplicated)
    return stats


def markdown(summary: Row) -> bytes:
    lines = [
        "# Bounded declaration comparison",
        "",
        (
            f"Matched {summary['matched']} of {summary['eligible']} assessment identities. "
            f"Unmatched {summary['unmatched']}. "
            f"Independent inspections complete for {summary['complete_inputs']} of "
            f"{summary['independent_assessments']} independent assessments."
        ),
        "",
        (
            "The table gives satisfied / violated / unknown and the definitive fraction. "
            "Each row uses the matched denominator. Subjects and roles overlap. "
            "The distinct row collapses identical semantic queries."
        ),
        "",
        "| Group | n | Queries | IEDC | ECAC without certificates | ECAC with certificates |",
        "|---|---:|---:|---|---|---|",
    ]
    for group, s in summary["groups"].items():
        cells = [
            f"{s[m]['SATISFIED']} / {s[m]['VIOLATED']} / {s[m]['UNKNOWN']} "
            f"({s[m]['definitive']}/{s['n']})"
            for m in RATERS
        ]
        lines.append(
            f"| {group} | {s['n']} | {s['distinct_queries']} | " + " | ".join(cells) + " |"
        )
    lines.extend(
        [
            "",
            "## Agreement with IEDC",
            "",
            (
                "Each 'only' column counts decisions where the other method abstained. "
                "A zero denominator means the rate is undefined."
            ),
            "",
            "| Group | ECAC | Exact | Jointly definitive agreement | Opposite decisions | ECAC only | IEDC only | Both unknown | Kappa |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for group, s in summary["groups"].items():
        for mode in ("without", "with"):
            t = s[mode + "_vs_iedc"]
            k = t["descriptive_kappa"]
            lines.append(
                f"| {group} | {mode} | {t['exact']}/{s['n']} | "
                f"{t['joint_agreement']}/{t['jointly_definitive']} | "
                f"{t['definitive_disagreements']} | {t['only_' + mode]} | {t['only_iedc']} | "
                f"{t['both_unknown']} | {k if k is not None else 'n/a'} |"
            )
    lines.extend(
        [
            "",
            (
                "Kappa is descriptive only for distinct queries with varying ratings on both sides. "
                "Repeated cases and shared inputs preclude independent-sample inference. "
                "No method is treated as ground truth. These are declaration decisions only."
            ),
            "",
            (
                f"See disagreements.csv for all {summary['differing_assessments']} rows with any unequal "
                "verdicts, including abstentions. See unmatched-assessments.csv for failed joins. "
                "The JSON also includes ECAC against ECAC. The matrix contains all nine cells per pair."
            ),
            "",
            "## Distinct query exceptions",
            "",
            *(summary["query_conflicts"] or ["None."]),
        ]
    )
    return ("\n".join(lines) + "\n").encode()


def report(
    out: Path, rows: list[Row], pairs: list[Row], unmatched: list[Row], provenance: Row
) -> Row:
    groups = {"all": pairs}
    for field in ("subject_system", "role"):
        for value in sorted({r[field] for r in rows}):
            groups[value] = [r for r in pairs if r[field] == value]
    groups["distinct"], conflicts = distinct(pairs)
    diffs: list[Row] = []
    for r in pairs:
        if len({r[m] for m in RATERS}) > 1:
            labels = {}
            for mode in ("without", "with"):
                labels[mode + "_difference"] = (
                    "same"
                    if r[mode] == r["iedc"]
                    else "IEDC_ONLY"
                    if r[mode] == Verdict.UNKNOWN
                    else "ECAC_ONLY"
                    if r["iedc"] == Verdict.UNKNOWN
                    else "DEFINITIVE_DISAGREEMENT"
                )
            diffs.append({**r, **labels})
    summary: Row = {
        "eligible": len(pairs) + len(unmatched),
        "matched": len(pairs),
        "unmatched": len(unmatched),
        "independent_assessments": len(rows),
        "independent_queries": len({r["query_id"] for r in rows}),
        "complete_inputs": sum(r["status"] == "COMPLETE" for r in rows),
        "differing_assessments": len(diffs),
        "query_conflicts": conflicts,
        "groups": {g: summarize(items, g == "distinct") for g, items in groups.items()},
        "provenance": provenance,
    }
    matrix = [
        {
            "group": group,
            "method_a": a,
            "method_b": b,
            "verdict_a": x,
            "verdict_b": y,
            "count": sum(r[a] == x and r[b] == y for r in items),
        }
        for group, items in groups.items()
        for a, b in PAIRS
        for x in Verdict
        for y in Verdict
    ]
    columns = [*KEYS, *RATERS]
    freeze(out / "paired-verdicts.csv", csv_bytes(pairs, columns))
    freeze(
        out / "unmatched-assessments.csv",
        csv_bytes(unmatched, ["assessment_id", "reason", "iedc_rows", "ecac_rows", "mapping_rows"]),
    )
    freeze(out / "agreement-matrix.csv", csv_bytes(matrix, list(matrix[0])))
    freeze(
        out / "disagreements.csv",
        csv_bytes(diffs, [*columns, "without_difference", "with_difference"]),
    )
    freeze(out / "comparison-summary.json", encode(summary))
    freeze(out / "comparison-summary.md", markdown(summary))
    return {
        k: summary[k]
        for k in ("eligible", "matched", "unmatched", "query_conflicts", "differing_assessments")
    }


def compare(path: Path, out: Path, archive: Path, ecac: Path, rows: list[Row]) -> Row:
    require(verified(path, out) == rows, "Independent results changed")
    data = load(path)
    folder = ecac.parent if ecac.is_file() else ecac
    require(ecac in (folder, folder / TABLE), "Use the bounded intent-aware decision table")
    manifest = json.loads((folder / "manifest.json").read_bytes())
    require(manifest["release"] == "completeness-v1", "Incompatible ECAC release")
    protocol = (archive / "cases/study/completeness-v1/protocol.yaml").read_bytes()
    require(sha(protocol) == manifest["design_sha256"]["protocol.yaml"], "Protocol mismatch")
    inputs = read_table(folder, manifest, "input-hashes.json")
    pins = json.loads(inputs)
    supplement = archive / "results/study/supplementary-v1"
    other = json.loads((supplement / "manifest.json").read_bytes())
    mapping = read_table(supplement, other, MAPPING)
    decisions = read_table(folder, manifest, TABLE)
    paired, missing = match(data, rows, archive, pins, index(decisions), index(mapping, True))
    return report(
        out / "comparison",
        rows,
        paired,
        missing,
        {
            "ecac_release": manifest["release"],
            "ecac_table_sha256": sha(decisions),
            "ecac_input_index_sha256": sha(inputs),
            "protocol_sha256": sha(protocol),
            "mapping_sha256": sha(mapping),
            "manifest_sha256": sha(path.read_bytes()),
            "independent_hashes_sha256": sha((out / "independent-results.sha256").read_bytes()),
            "comparison_sha256": sha(Path(__file__).read_bytes()),
        },
    )
