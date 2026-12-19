"""Build, verify or prepare a blind packet for the offline supplementary analysis."""

import argparse
import hashlib
import json
import tempfile
import tomllib
from pathlib import Path

from completeness_evaluation import ECAC, NAIVE, read
from completeness_pins import DESIGN, ROOT
from report_evaluation import write
from run_evaluation import hashes, implementation
from supplementary_artifacts import check
from supplementary_audit import ablations, certificates, diagnostics, statistical
from supplementary_comparison import ledger, reflexion, sensitivity, transitions
from supplementary_validation import AUTO, HUMAN, C, E, H, catalog, declarations, expert, index

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import Row, fingerprint
from archdrift.experiments.evaluation_replay import document

ARCHIVE = C.parent / "supplementary-v1"


def compare(actual: dict[str, str], expected: dict[str, str], kind: str) -> None:
    changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    check(not changed, f"Missing, modified or unexpected {kind}: {', '.join(changed)}")


def inputs(adjudication: Path | None, assessments: Path | None) -> Row:
    frozen = json.loads((C / "input-hashes.json").read_bytes())
    manifest = json.loads((C / "manifest.json").read_bytes())
    parent = json.loads((E / "manifest.json").read_bytes())
    for folder, release in ((E, parent), (C, manifest)):
        for name, digest in release["artifacts_sha256"].items():
            path = (folder / name).relative_to(ROOT).as_posix()
            check(frozen.setdefault(path, digest) == digest, f"Conflicting input hash {path}")
    for name, digest in manifest["design_sha256"].items():
        frozen[(DESIGN / name).as_posix()] = digest
    for path, digest in sorted(frozen.items()):
        check(
            (ROOT / path).is_file() and sha(ROOT / path) == digest,
            f"Missing or modified input {path}",
        )
    extra = [C / "manifest.json", E.parent / "baseline-v1/baseline-violations.csv"]
    frozen.update({p.relative_to(ROOT).as_posix(): sha(p) for p in extra})
    code = implementation()
    compare(code, parent["implementation_lf_sha256"], "code")
    files = [
        *(ROOT / "tools").glob("supplementary_*.py"),
        *(ROOT / p for p in manifest["code_lf_sha256"]),
        *H.glob("*.csv"),
        *H.glob("*.json"),
        H / "README.md",
    ]
    for p in files:
        name = p.relative_to(ROOT).as_posix()
        code[name] = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        check(
            code[name] == manifest["code_lf_sha256"].get(name, code[name]), f"Modified code {name}"
        )
    return dict(
        raw_sha256=frozen,
        lf_sha256=code,
        private_sha256={
            k: sha(p)
            for k, p in (("adjudication", adjudication), ("assessments", assessments))
            if p
        },
    )


def report(out: Path, summary: Row) -> None:
    review = summary["expert"]
    d = summary["declarations"]
    s = summary["scores"]
    e, n = (s["A_reference/" + method] for method in (ECAC, NAIVE))
    adjusted = s["C_baseline_aware/" + ECAC]
    audit = summary["certificates"]
    hits = summary["mutations"]
    base = summary["reflexion"]
    [gain] = [
        x
        for x in summary["statistics"]["contrasts"]
        if x["left"] == "Deployment" and x["right"] == "Deployment+Runtime"
    ]
    write(
        out / "README.md",
        """# Supplementary offline analysis

Start with [findings](scientific-summary.md), [limitations](limitations.md) and
[reproduction](../../../docs/reproduction.md#supplementary-analysis).
The [structural](../evaluation-v1/report.md), [declaration](../completeness-v1/report.md)
and [design review](../expert-validation-v1/README.md) archives remain intact.

| Question | Analysis |
|---|---|
| Which design decisions are pending? | [Expert validation](validation/expert-validation.md) |
| Which queries were checked? | [Validation](validation/declaration-validation.md) |
| How do labels affect scores? | [Sensitivity](sensitivity/ground-truth-sensitivity.md) |
| What varies across systems? | [System effects](sensitivity/statistical-summary.md) |
| What do the certificates cover? | [Independence audit](certificates/certificate-independence.md) |
| Why were edits missed? | [Mutation diagnostics](diagnostics/mutation-failure-analysis.md) |
| Which decisions changed? | [Abstention](decisions/abstention-analysis.md) |
| Which policies are comparable? | [Reflexion baseline](baselines/reflexion-baseline.md) |

[Summary](summary.json) reports counts and proportions. The [manifest](manifest.json)
binds all generated files except itself. [Inputs](input-hashes.json) use raw SHA-256
for artifacts and LF normalization for code and the public expert exports. Imported
private records are identified by digest only. No raw submissions are distributed.
""",
    )
    write(
        out / "scientific-summary.md",
        f"""# Findings

## Archived observations

The full structural analysis detected {hits["hits"]}/{hits["total"]} paired mutations.
Naive Union decided {n["definitive"]}/{n["total"]} checks. ECAC decided
{e["definitive"]}/{e["total"]}. Incorrect satisfaction fell from {n["incorrect_satisfactions"]}
to {e["incorrect_satisfactions"]} among {e["expected_violations"]} targets.
Witness-Only Union and ECAC agreed across the structural views.

The initial design review matched on {review["matches"]}/{review["eligible"]} pairs
(κ = {review["kappa"]:.4f}), with {review["jointly_accepted"]} joint acceptances,
{review["joint_revisions"]} joint revisions and {len(review["disagreements"])} splits.
{len(review["pending"])} action cases await adjudication. Initial agreement cannot
establish final acceptance.

## Retrospective estimates

Removing the same documented baseline discrepancies leaves {adjusted["total"]} checks
and {adjusted["false_positive"]} ECAC incorrect violations. Of {hits["hits"]} paired hits,
{hits["confirmed"]} have descriptor confirmation. [Misses](diagnostics/failure-taxonomy.csv)
reflect extraction limits, unconfirmed activation, absence, exposure and identity mismatches.
Deployment plus runtime gains {gain["difference_pp"]:.1f} percentage points over deployment
alone. The whole-system bootstrap range is {100 * gain["difference_lo"]:.1f} to
{100 * gain["difference_hi"]:.1f} points. Only three subject systems contribute.

Certification moved bounded coverage from {d["assessments"]["before"]}/{d["assessments"]["total"]}
to {d["assessments"]["after"]}/{d["assessments"]["total"]}. Deduplication gives
{d["contexts"]["before"]} to {d["contexts"]["after"]} definitive decisions among
{d["contexts"]["total"]} queries. Naive Union reached the same verdict by assumed absence
in {summary["transitions"]["assumed_to_certified"]} cases supported by certificate proofs.
The archive contains {audit["issued"]} slices with {audit["conflicts"]} conflicts.
Shared inputs constrain independence. The {audit["synthetic_controls"]} synthetic controls
exercise semantics separately.

Among {d["transitions"]} transitions, {d["transitions"] - d["previously_unlabelled"]} had
prior author labels. Direct checks agreed on
{d["sources"][AUTO]["assessments"]["consistent"]}/{d["previously_unlabelled"]}
previously unlabelled rows across {d["review_contexts"]} distinct queries.
Independent human submissions cover
{d["sources"][HUMAN[1]]["contexts"]["total"]} of {d["review_contexts"]} review contexts.
See the [source breakdown](validation/declaration-validation-summary.json) for unresolved
and conflicting outcomes. Automated consistency cannot establish independent accuracy.

The Reflexion Model-inspired structural baseline matched Naive Union on
{base["matching_naive"]}/{base["eligible_mutant_assessments"]} comparable decisions.
All methods share {base["eligible_mutations"]} eligible mutations. The structural
baseline detected {base["paired_hits"]["Reflexion Model-inspired structural baseline"]}.
""",
    )
    write(
        out / "limitations.md",
        """# Interpretation and replication limits

- Retrospective scope selection and controlled interventions limit generalization.
  Same-system observations, shared baselines, evidence views and repeated queries
  cannot be treated as independent trials. Bootstrap ranges describe this corpus.
- Model negatives assume satisfaction outside the targeted set. The common exclusion
  scenario depends on an earlier observed baseline audit. Neither establishes ground truth.
- A missing observation cannot establish removal. Declared, potential and executed
  interactions answer different questions. A descriptor change cannot establish activation.
- Automated checks use a restricted grammar over the same pinned bytes and contracts.
  Agreement can coexist with a shared error. Human roles require coordinator verification.
  The initial expert assessment exposed design expectations and has no accuracy endpoint.
- The earlier Zenodo draft describes completeness-v1 only. Its version, creator and
  project license match that archive. Review authorship, licenses, privacy and scope
  before any deposit. No publication or identifier is implied.
""",
    )


def build(
    out: Path,
    source: Row,
    adjudication: Path | None = None,
    assessments: Path | None = None,
    packet: Path | None = None,
) -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]
    metadata = json.loads((C / "zenodo-metadata.json").read_bytes())
    check(
        metadata["version"] == C.name
        and metadata["creators"] == project["authors"]
        and metadata["license"] == project["license"]["text"].lower(),
        "Draft metadata mismatch",
    )
    specs = catalog()
    records = index(read(E / "evidence-inventory.csv"), "mutation", "role")
    check(
        set(records) == {(m, role) for m in specs for role in ("baseline", "mutant")},
        "Missing role evidence",
    )
    validation = out / "validation"
    validation.mkdir()
    reviews, changes = expert(validation, specs, records, adjudication)
    decl, mapping = declarations(validation, specs, records, assessments, packet)
    if packet:
        return
    for directory in ("sensitivity", "certificates", "diagnostics", "decisions", "baselines"):
        (out / directory).mkdir()
    pairs = ledger(specs, mapping)
    views = ablations(specs)
    scores = sensitivity(out / "sensitivity", pairs, changes)
    summary = dict(
        expert=reviews,
        declarations=decl,
        scores=scores,
        certificates=certificates(out / "certificates"),
        mutations=diagnostics(out / "diagnostics", specs, records, pairs, views),
        transitions=transitions(out / "decisions", pairs, scores),
        statistics=statistical(out / "sensitivity", specs, pairs, views, decl),
        reflexion=reflexion(out / "baselines", specs, pairs),
    )
    report(out, summary)
    document(out / "summary.json", summary)
    document(out / "input-hashes.json", source)
    artifacts = hashes(out)
    document(
        out / "manifest.json",
        dict(
            release=ARCHIVE.name,
            artifacts_sha256=artifacts,
            digest=fingerprint(artifacts),
            algorithm="SHA-256, excluding manifest.json",
        ),
    )


def verify(
    out: Path, source: Row, adjudication: Path | None = None, assessments: Path | None = None
) -> None:
    expected = json.loads((out / "input-hashes.json").read_bytes())
    for kind, items in source.items():
        compare(items, expected[kind], kind)
    with tempfile.TemporaryDirectory() as scratch:
        replay = Path(scratch)
        build(replay, source, adjudication, assessments)
        compare(hashes(out), hashes(replay), "artifacts")
        check(sha(out / "manifest.json") == sha(replay / "manifest.json"), "Changed manifest.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Fresh directory to build or existing one to verify"
    )
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--review-packet", type=Path, help="New private review workspace")
    parser.add_argument("--adjudication", type=Path)
    parser.add_argument("--assessments", type=Path)
    args = parser.parse_args()
    packet = args.review_packet
    if packet and (args.verify or args.output or args.adjudication or args.assessments):
        parser.error("Generate a fresh packet separately from analysis and imports")
    if not (args.verify or args.output or packet):
        parser.error("Choose --verify, --output or --review-packet")
    out = (args.output or ARCHIVE).resolve()
    if (args.adjudication or args.assessments) and out == ARCHIVE:
        parser.error("Use a separate --output version when importing protected records")
    try:
        source = inputs(args.adjudication, args.assessments)
        if packet:
            with tempfile.TemporaryDirectory() as scratch:
                build(Path(scratch), source, packet=packet)
            print("Prepared private packet. Share only the blind directory.")
        elif args.verify:
            verify(out, source, args.adjudication, args.assessments)
            print("Verified supplementary analysis offline")
        else:
            out.mkdir(parents=True, exist_ok=False)
            build(out, source, args.adjudication, args.assessments)
            print("Built", out.name)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Analysis failed: {exc}\n")


if __name__ == "__main__":
    main()
