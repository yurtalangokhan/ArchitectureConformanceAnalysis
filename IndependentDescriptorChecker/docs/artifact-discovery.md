# Discovery before evaluation

I used the local ArchitectureDrift archive at c563b2066770d2fe142344ae948e3513e558e1db.
The acquisition index is evidence/study/completeness-v1/bindings.json.
The file digests in cases/study/completeness-v1/inputs.json authenticate the
index, role descriptors, overlay and defaults projection. The acquisition
records under evidence/study/acquisition-v1 and acquisition-v2 name each
original file, SHA-256, system, variant, patch digest and upstream commit.
The three subject Git object stores are available locally.

| Subject | Locked commit | Original descriptor | Bound acquisitions | Unique primary files |
|---|---|---|---:|---:|
| Astronomy Shop | 6a89faba15c8097c4bd82bcc15d906ac70baccd9 | compose.yaml | 6 | 5 |
| eShop | b4a40872005d4bb29e5b1fa1ff7e244143d39215 | src/eShop.AppHost/Program.cs | 7 | 6 |
| TeaStore | 34b37f7e7be433ce72d5f9455e66922a13116749 | examples/docker/docker-compose_default.yaml | 7 | 6 |

All three baseline hashes match the pinned LF blobs converted to the
acquisition's CRLF bytes. All 17 applicable patch files under
mutations/patches match the respective acquisition hashes. The 14 changed
postimages are archived. AS-M10, ES-M10 and TS-M10 each bind the original
baseline bytes. No postimage substitution or reconstruction is needed here.
All 20 acquisition hashes match the bound files. The v2 TeaStore case
uses the original v1 baseline. An acquisition is distinct from a contract
assessment and from a unique sequence of bytes.

Astronomy Shop uses compose.full.yaml (identical to the upstream LF blob).
The archive includes address-defaults.json, a projection of .env with its
original SHA-256. Every projected assignment occurs in the pinned .env.
The checker reads the original .env via git show at the lock revision.
Its LF blob matches 4bd47690770336dcdd68fe217436ad9640d5cadc98dfaffa61450ee4cf882334.
The working-tree CRLF digest differs. No ambient environment or unrelated
overlay is applicable. No companion is required for the other subjects.

## Population and boundaries

Use cases/study/evaluation-v1/master-suite.yaml and the declaration section
of cases/study/completeness-v1/protocol.yaml. The 16 historical cases do
not identify the required expanded paired acquisitions. Benign variants
are outside the paired roster. The remaining case files identify contract
documents in cases/study/ablation-v1 and, for TS-M11, acquisition-v2.
Their alias lists are empty. Service and registry names follow the node
types in ablation-v1/expanded-v1.yaml and match the original service keys
or project names. The supported obligations are direct CALLS between
services and explicit DISCOVERS_VIA to the registry. Mediation requires
both legs and the direct prohibition where specified. See
docs/research/evidence-completeness.md in the archive for the logical rules.

| Subject | Applicable contract IDs | Pairs using these contracts | Role assessments | Semantic queries |
|---|---|---:|---:|---:|
| Astronomy Shop | AS-C007, AS-C008, AS-C011 | 5 | 30 | 15 |
| eShop | ES-C006, ES-C011 | 6 | 24 | 12 |
| TeaStore v1 | TS-C006, TS-C010 | 5 | 20 | 10 |
| TeaStore v2 | TS-C011 | 1 | 2 | 2 |

The neutral protocol does not give a canonical query hash formula.
Group by pinned subject, descriptor bytes, companion bytes, scope and
full contract identity and parameters. Role and mutation do not change
the predicate. This gives 76 reproducible assessments and 39 queries
before checking. Neither count is an eligibility test. A matching count
alone cannot establish identical grouping. No inventory or label is needed.

Exposure, access ownership, non-service mediation legs and communication
modes quantify outside this language. Startup ordering, broker imports,
database hosts, proxy configuration, port publishing, alternate service
discovery, callbacks and source or runtime behavior remain outside scope.
No missing original inputs or ambiguous service aliases were found for
the bounded population. The exact historical and contract exclusions
are enumerated by preparation and carried to exclusions.csv.
