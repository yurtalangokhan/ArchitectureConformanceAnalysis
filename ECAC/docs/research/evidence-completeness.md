# Evidence-completeness-aware architecture conformance

## Research question and boundary

When does a reconstructed architecture justify a definitive contract verdict? The [integrated report](../../results/report.md) compares three decision rules and evaluates bounded declarations separately. The evaluators use the existing canonical graph, adapters, candidate normalization, set union, and evidence support. The graph key remains `(source, relation, target)`. Policies are explicit arguments outside the legacy contract documents. The historical comparisons below use the original 16 paired cases.

The [comparison](../../results/study/contracts-v1/comparison.md) uses the [historical suite](../../cases/study/baseline-v1.yaml) and its verified role separation. The [decision file](../../results/study/contracts-v1/assessments.json) identifies inputs by SHA-256 and records the implementation fingerprint. This is offline reanalysis. No new workloads, source scans or deployments are needed.

## Claims and admissible evidence

For a view V and canonical edge e, let W(e,f) be its `RelationSupport` records in family f. The caller selects a `Policy` with an intent and a named scope. Presence requires a positive witness in an admissible family. Co-occurrence of two nodes supplies no edge witness.

| Intent | Admissible records | Meaning of a positive witness |
|---|---|---|
| DECLARED | DEPLOYMENT_CONFIG, REPOSITORY_CONFIG, API_SPEC | A dependency declared in configuration or an explicit specification. An API endpoint alone does not identify a caller. |
| POTENTIAL | SOURCE_CODE | The analyzed source contains a possible interaction under the resolver's semantics. Reachability and execution remain unproved. |
| OBSERVED | RUNTIME_TRACE | An interaction was recorded for this observation scope. For example a client span can establish an attempt without establishing a successful response. |
| STRUCTURAL | Disjunction of the three families | A connector has support in at least one architectural aspect. This is the broad projection used for historical model agreement. |

The family of a record follows its `EvidenceType`. A policy never changes the graph identity. In particular, a configured CALLS edge establishes only a declared connector for that family. A source match and a silent execution can coexist. Multiple records with the same meaning do not confer greater weight.

A reconstruction mode selects the available inputs. An intent selects the claim. A Runtime-only view can be used as an input ablation for a structural claim. That does not redefine the structural oracle as a log of calls.

## Completeness and conflicts

Presence coverage in [coverage.py](../../src/archdrift/analysis/coverage.py) measures overlap with a reference model. It cannot establish whether an unobserved relation exists. The optional `CompleteSlice` in the same module is an external assertion of exhaustive enumeration, independent of the contract and mutation oracle.

A slice fixes all of the following.

- Observed graph metadata, including system, role, variant, reconstruction mode and revision.
- A scope identifier shared with the assessment policy. It must identify the exact artifact set or source boundary and, for an observation claim, the execution, instrumentation boundary and observation interval. The historical comparison uses mutation ID, role and mode to index the audited files and hashes. Reuse of an identifier for a different boundary invalidates a certificate.
- One family identified by the proof record, one relation type, and the source and target. An explicitly null source means every source for that target. A null target means every target for that source. At least one component must be fixed.
- The complete inventory of matching canonical identities, possibly empty, a nonempty justification and a proof record with artifact and locator. The caller must establish exhaustiveness for the entire selected family in this scope. A single descriptor does not close a family spanning multiple descriptors.

A defensible example is an independently checked, exhaustive enumeration of a bounded declaration language over all designated artifacts. Runtime absence requires an independent argument that every relevant interaction within the claimed boundary would necessarily have been captured, retained, attributed and recognized. Endpoint coverage, clean execution, passing workloads, span counts, full sampling and successful parsing do not supply that argument. The original cohort supplies no completeness certificates. The [bounded declaration analysis](../../results/study/completeness-v1/certificate-validation.csv) separately compares inventories from verified descriptors with the reconstructed observations. A direct binding certificate is valid only for the named declaration language.

For an existential predicate Q, compare the observed identities and each applicable certified inventory on their intersection with Q. A symmetric difference marks the affected family and identities disputed. A certificate never inserts a relation. A certificate for a narrower slice can expose a conflict but cannot close a larger query.

1. **Present** holds if any admissible matching identity has an undisputed positive witness. A separate disputed identity cannot erase such a witness.
2. **Absent** holds if there is no witness, every admissible family has a matching slice covering all of Q, and there is no relevant dispute.
3. **Unknown** holds otherwise. A same-family contradiction yields `CONFLICT`. A missing completeness guarantee yields `INCOMPLETE_SCOPE`.

Disagreement about different families is compatible. A deployment declaration and a certified lack of observed interaction can both hold. A declared witness and a contradictory inventory of the same declarations require abstention for that identity. An independent positive family can still decide a disjunctive structural claim. No vote or confidence score resolves disputes.

## Contract decision semantics

Let P(Q) take values T, F and U for present, absent and unknown. Negation interchanges T and F and preserves U. A conjunction is false if any conjunct is false, true only if every conjunct is true, and unknown otherwise. A disjunction is true if any disjunct is true, false only if every disjunct is false, and unknown otherwise. Map T to SATISFIED, F to VIOLATED and U to UNKNOWN. A decisive violation survives incomplete evidence for other obligations.

| Contract | Obligations for satisfaction |
|---|---|
| FORBIDDEN_RELATION | ¬P(source, relation, target). |
| REQUIRED_RELATION | P(source, relation, target). |
| RESOURCE_OWNERSHIP | For each restricted access type, no source other than the owner accesses the resource. Closure covers all inbound callers. Owner access itself is optional. |
| EXPOSURE | No outbound EXPOSES_TO targets outside the allowlist. If exposure is required, at least one allowed target must have support. Absence of all allowed alternatives can violate this second obligation independently. |
| MEDIATION | Both configured legs must exist. If direct communication is forbidden, the specified direct edge must also be absent. This checks structural mediation and cannot establish that both legs occurred in one causal request. |
| COMMUNICATION_MODE | For every canonical relation type outside the allowed set, the corresponding edge between the endpoints must be absent. An allowed relation alone cannot establish satisfaction. |

Ownership and exposure quantify over unseen components as well as known ones. Enumerating observed nodes never closes an open-ended set. A disallowed exposure, non-owner access or bypass is decisive even if a named allowed target, owner or mediator is missing. Communication modes range over the finite canonical relation vocabulary. An unrestricted mode contract is vacuously satisfied.

[ECAC](../../src/archdrift/analysis/ecac.py) returns the contract ID, explicit policy, verdict, reason, supporting fingerprints and gaps. `FORBIDDEN_PRESENT` takes precedence over `REQUIRED_ABSENT` if both decide a violation. `OBLIGATIONS_MET` indicates satisfaction. For unknown results, conflicts take precedence over incomplete scope. Gaps specify the family, query endpoints, relation and any excluded components. The report resolves supporting fingerprints to evidence type, artifact and locator without copying raw traces. Fingerprints use the complete original evidence record. Deterministic ordering and deduplication make input order immaterial.

## Fair comparison and oracle alignment

The unmodified [legacy evaluator](../../src/archdrift/analysis/conformance.py) remains independently executable. For STRUCTURAL, Naive Union receives the original canonical graph. For a narrower diagnostic intent the wrapper selects nodes and edges with admissible support before calling that same evaluator. ECAC applies the identical family policy to support records in the same reconstruction. A legacy NOT_EVALUABLE becomes UNKNOWN for reporting, with missing nodes retained. Legacy satisfaction or violation by missing edges remains a definitive legacy decision and is labelled `LEGACY_ASSUMED_ABSENCE`. The wrapper does not grant it an absence proof.

The experiment evaluates baseline and mutant separately for every case. It does not feed expected outcomes into inference. Only mutant STRUCTURAL assessments are scored against the historical finite contract model. The runner validates the oracle's contract set against the controlled graph transformation. Each expected ID is a model positive. The remaining evaluable IDs are model negatives for this agreement calculation. These negatives are assumptions of the curated model and cannot certify actual architectural conformance. All observations remain in the report. Baselines, reused captures, ablations and narrower intents are never pooled into the denominator.

### Historical semantic mismatches

- The frozen contracts often say “invoke” while the mutation oracles encode a canonical CALLS connector. ES-M02 adds only an Aspire `WithReference` in its [patch](../../mutations/patches/eshop/ES-M02.patch). AS-M02 and TS-M02 add configuration and gated code. Their frozen connector witnesses do not prove execution.
- AS-M03 has configuration, source and runtime support. ES-M03 and TS-M03 have configuration and runtime support under their profiles. A missing static finding cannot invalidate a trace or establish that no implementation exists.
- AS-M04, ES-M04 and TS-M04 are positive connector mutations with no target witness in the recorded views. ECAC abstains. All three remain in the positive denominator.
- A publish or subscription observation supports that mode within its execution. It cannot close all other modes. The historical communication contracts use the full allowed-relation sets encoded in YAML.
- AS-C001 in AS-M02 and AS-M03 persists from baseline. It disagrees with the mutant reference labels and remains in model false positives for both methods. It is never credited as a new violation. Paired detection and contract model agreement have different denominators and meanings.

The narrower intent tables report verdict distributions only. Historical connector labels do not independently establish complete declaration, potential-interaction or observed-interaction ground truth. UNKNOWN → VIOLATED documents a new observation with uncertain attribution. A definitive introduction requires a justified comparable SATISFIED baseline, a VIOLATED mutant and independent control of the change. Legacy closed-world transitions alone cannot supply this causal evidence.

## Metrics

The [CSV](../../results/study/contracts-v1/comparison.csv) gives counts and unrounded ratios per method and view. The unit is one mutant–contract instance. There are 86 per view, comprising 16 model positives and 70 model negatives. Define the following table for the same labelled rows in each method.

| Expected | VIOLATED | SATISFIED | UNKNOWN |
|---|---:|---:|---:|
| Violation | TP | IS | U+ |
| Satisfaction | IV or FP | TN | U− |

Let P = TP + IS + U+, N = TN + IV + U−, T = P + N and D = TP + TN + IS + IV. The detection false-negative count is IS + U+. Unknown negatives never count as true negatives.

| Metric | Definition |
|---|---|
| Precision | TP / (TP + IV) |
| Recall | TP / P |
| F1 | Harmonic mean of precision and recall. Zero when both are defined and zero. |
| Decision coverage | D / T |
| Unknown rate | (U+ + U−) / T |
| Incorrect satisfaction rate | IS / P |
| Incorrect violation rate | IV / N |
| Conditional accuracy | (TP + TN) / D |
| Overall effectiveness | (TP + TN) / T |
| Evidence provenance completeness | Definitive decisions with nonempty support and every supporting fingerprint resolved to a record with artifact and locator, divided by D. |

A zero denominator gives null in JSON, a blank CSV cell and N/A in the report. Provenance measures traceability of decisive support. It does not measure trace completeness, correctness of instrumentation or the quality of a proof. A legacy absence assumption lacks a supporting absence record. Conditional accuracy and provenance must be read with coverage and effectiveness. Abstaining on every case cannot improve effectiveness.

## Assumptions and limits

Sound positive results depend on faithful adapters, correct endpoint resolution, canonical classification and correct role binding. The TeaStore datastore misclassification in the baseline audit illustrates this dependency. Sound negative results additionally require truthful, exhaustive slice inventories and compatible scopes. The evaluator validates structure, scope and contradictions. It cannot independently prove an inventory exhaustive. The current tests exercise certified absences and compound contracts with bounded fixtures. The historical cohort contains only prohibitions and communication restrictions. It supports no empirical claim about certified absence accuracy or the other four contract kinds.

The [baseline audit](../../results/study/baseline-v1/empirical-validity-report.md) documents reused baselines, incomplete execution provenance and acquisition limitations. Case counts are descriptive. Reused baseline observations are correlated. No model performance gain follows from a lower error count accompanied by more abstentions.

## Reproduction

From the repository root with the existing development environment, run the following PowerShell commands.

```powershell
.\.venv\Scripts\python.exe tools/run_contract_comparison.py
.\.venv\Scripts\python.exe -m pytest tests/test_ecac.py
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check
.\.venv\Scripts\python.exe -m mypy src tests tools
```

The comparison reads the checked-in evidence only. To run a single method independently, call `naive_union(view, document, policy=policy)` or `assess_document(view, document, policy=policy, completeness=certificates)` from `archdrift.analysis.ecac`. Omit certificates when there is no independent guarantee.
