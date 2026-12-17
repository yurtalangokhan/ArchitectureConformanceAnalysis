# Intent and extraction limits

The table retains every extension target under certificate-free ECAC on mutant inputs.
Intent distributions are descriptive. Structural labels cannot certify family-specific accuracy.

| Case | Target | Declared | Potential | Observed | Structural |
| --- | --- | --- | --- | --- | --- |
| AS-M07 | AS-C007 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| AS-M08 | AS-C008 | VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| AS-M09 | AS-C009 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| AS-M10 | AS-C010 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| AS-M11 | AS-C011 | VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| ES-M06 | ES-C006 | UNKNOWN | SATISFIED | UNKNOWN | SATISFIED |
| ES-M07 | ES-C007 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| ES-M08 | ES-C007 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| ES-M08 | ES-C008 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| ES-M09 | ES-C009 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| ES-M10 | ES-C010 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| ES-M11 | ES-C011 | VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |
| TS-M06 | TS-C006 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TS-M07 | TS-C007 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TS-M08 | TS-C007 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TS-M08 | TS-C008 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TS-M09 | TS-C009 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TS-M10 | TS-C010 | UNKNOWN | UNKNOWN | VIOLATED | VIOLATED |
| TS-M11 | TS-C011 | VIOLATED | UNKNOWN | UNKNOWN | VIOLATED |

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
