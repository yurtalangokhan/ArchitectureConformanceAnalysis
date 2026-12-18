# Expert review of the 33 mutation designs

**30 of 33 initial decisions matched (90.91%, unweighted Cohen’s κ = 0.765).**
Both reviewers accepted 23 designs and requested revisions to seven. Neither
used `reject`. The [adjudication file](adjudication.csv) contains no final
decisions or reasons. AS-M02, ES-M04 and TS-M02 therefore remain unresolved
in this release. No post-consensus acceptance rate is available.

| System | Designs | Both accept | Both revise | Split | Matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| OpenTelemetry Astronomy Shop | 11 | 7 | 3 | 1 | 10/11 |
| .NET eShop | 11 | 8 | 2 | 1 | 10/11 |
| TeaStore | 11 | 8 | 2 | 1 | 10/11 |
| **Total** | **33** | **23** | **7** | **3** | **30/33** |

## Why the decisions differed

All three splits concerned whether an activation condition needed explicit
documentation. R1 requested a revision and R2 accepted the design in each
case. Both reported medium confidence. The patches specify these conditions.

| Mutation | Conditional interaction | Required inputs |
| --- | --- | --- |
| [AS-M02](../../../mutations/patches/astronomy-shop/AS-M02.patch) | Payment to shipping during charge handling | First `x-archdrift-as-m02` metadata value equal to `true` and a configured `SHIPPING_ADDR` |
| [ES-M04](../../../mutations/patches/eshop/ES-M04.patch) | Payment Processor to Identity API on stock confirmation | `ARCHDRIFT_ES_M04_TRIGGER=true` |
| [TS-M02](../../../mutations/patches/teastore/TS-M02.patch) | Auth to image during login | `ARCHDRIFT_TS_M02_TRIGGER=true` and a nonblank `IMAGE_ADDR` |

Both reviewers requested similar activation details for AS-M04 and TS-M04.
The other five joint revision requests concerned the scope of a declaration.
AS-M08, AS-M11, ES-M11 and TS-M11 already carried the `DECLARED` label.
[ES-M02](../../../mutations/patches/eshop/ES-M02.patch) carried `STRUCTURAL`.
Its AppHost change declares a reference to the Webhooks API without adding
a WebApp call site. The original labels remain available for comparison.

## What the review covers

The [protocol](../completeness-v1/reviewer-guidelines.md) asks reviewers to
assess the proposed changes, contract expectations and evidence scope using
the design packet. Both submissions match the [original proposals](../completeness-v1/ground-truth-review-template.csv)
on every design field. The packet omitted detector results but disclosed
the authors’ expectations, which may have influenced judgments. The records
cannot establish reviewer independence or prior exposure to results.

The unit is one mutation. ES-M08 and TS-M08 each target two contracts and
each contributes one pair. A conditional call site does not establish that
the call ran. A declaration alone cannot establish a runtime interaction,
and missing observations cannot prove removal. This review does not score
detectors, change archived results or supply accuracy labels for the
[36 unlabelled declaration transitions](../completeness-v1/tables/coverage.csv).

## Replication files

- [R1](reviewer-a.csv) and [R2](reviewer-b.csv) list the initial decisions and
  confidence levels for each mutation. Raw submissions and free text stay private.
- [Adjudication](adjudication.csv) preserves both initial votes and the match
  flag. Only a documented resolution can fill `final_decision` and
  `adjudication_reason`.
- [The decision table](decisions.csv) links the design and review by `mutation`. The
  `targets` field uses `|` between contract IDs. `initial_agreement` retains
  the common rating. `unresolved` leaves `decision` blank despite two complete
  ratings. A request to revise supplies no evidence of subsequent approval.
  The `clarification` field summarizes the relevant patch and review issue in
  new wording. It records no additional vote.
- [Agreement](reviewer-agreement.json) reproduces the supplied initial
  comparison at full precision. [Summary](summary.json) includes the decision
  matrix, counts by system and unresolved IDs.
- [Manuscript excerpt](manuscript.tex) contains a LaTeX paragraph and table.

## Reproduce the comparison

R1 recorded 23 accepts and 10 revisions. R2 recorded 26 accepts and seven
revisions. All 33 pairs were complete. Expected agreement from the marginal
counts is `(23 × 26 + 10 × 7 + 0 × 0) / 33² = 668/1089`. With observed
agreement `30/33`, Cohen’s κ is `(30/33 − 668/1089) / (1 − 668/1089) = 322/421`.
Confidence has no weight in the calculation.

Run the following in PowerShell from the repository root with the
[project environment](../../../README.md#installation) active. It verifies
the roster, agreement, decisions and counts using public files only.

```powershell
@'
import csv, json, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "tools")
from completeness_review import TEMPLATE, agreement

root = Path("results/study")
out = root / "expert-validation-v1"

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    by_id = {r["mutation"]: r for r in rows}
    assert len(by_id) == len(rows)
    return by_id

design = read(root / "completeness-v1" / TEMPLATE)
ra, rb = (read(out / f"reviewer-{key}.csv") for key in ("a", "b"))
adjudication = read(out / "adjudication.csv")
cases = read(out / "decisions.csv")
assert design.keys() == ra.keys() == rb.keys() == cases.keys() == adjudication.keys()
a, b = ({m: r["reviewer_decision"] for m, r in data.items()} for data in (ra, rb))
for m, pair in adjudication.items():
    assert (pair["reviewer_a"], pair["reviewer_b"]) == (a[m], b[m])
    assert pair["agreement"].lower() == str(a[m] == b[m]).lower()
    assert not pair["final_decision"] and not pair["adjudication_reason"]
stats = agreement(a, b, set(design))
assert stats == json.loads((out / "reviewer-agreement.json").read_bytes())
summary = json.loads((out / "summary.json").read_bytes())
pairs = Counter((a[m], b[m]) for m in design)
matrix = summary["initial_decisions_r1_by_r2"]
assert pairs == Counter({(i, j): n for i, row in matrix.items() for j, n in row.items()})
for m, row in cases.items():
    assert all(row[k] == design[m][k] for k in ("system", "targets", "proposed_intent"))
    assert row["decision"] == (a[m] if a[m] == b[m] else "")
    assert row["decision_basis"] == ("initial_agreement" if a[m] == b[m] else "unresolved")
    assert (row["clarification_type"] != "none") == bool(row["clarification"])

def check(ids, reported):
    assert len(ids) == reported["mutations"]
    assert sum(a[m] == b[m] for m in ids) == reported["initial_matches"]
    assert sorted(m for m in ids if not cases[m]["decision"]) == reported["unresolved"]
    decided = Counter(cases[m]["decision"] for m in ids if cases[m]["decision"])
    assert decided == Counter(reported["decisions"])
    notes = Counter(cases[m]["clarification_type"] for m in ids)
    assert notes == Counter(reported["clarification_types"])

check(set(design), summary["total"])
assert set(summary["by_system"]) == {r["system"] for r in design.values()}
for system, values in summary["by_system"].items():
    check({m for m in design if design[m]["system"] == system}, values)
print(stats, summary["total"], sep="\n")
'@ | python -
```
