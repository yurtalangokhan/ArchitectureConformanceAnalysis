# Experimental protocol for study v1

## Question and unit

How closely does certificate-enabled ECAC agree with an independently
implemented exhaustive checker over identical bounded declaration queries
and original artifacts? An assessment is one contract applied to one role
of one mutation pair. Baseline and mutant are evaluated separately.
The second unit is a semantic query, which can recur in several pairs.
Both analyses are descriptive.

## Selection and locking

1. Follow the evaluation-v1 suite and completeness-v1 declaration protocol.
   Require the two expanded non-runtime acquisitions, with a unique baseline
   and matching variant. Use only role identity, system and alias metadata,
   contract document paths and acquisition records. See the
   [discovery audit](artifact-discovery.md) for the files and pins.
2. Use the expanded service and registry identifiers. Retain a contract only
   if every obligation belongs to the direct declaration language. The
   excluded population consists of 16 historical cases without expanded
   pairs and 49 case-contract combinations outside the language. These
   are different units. The latter include 16 exposure, 11 ownership,
   11 communication-mode and 11 mixed mediation combinations.
3. Bind original artifact SHA-256 values to both roles. Primary descriptor
   hashes must agree across the archive index and acquisitions. Retain
   companion, patch and contract hashes. The pin audit reads Git blobs and
   applies archived descriptor hunks in private temporary directories.
   It verifies the acquisition's CRLF form. Execution reads the verified
   archived postimages directly. No preimage is reconstructed from decisions.
4. Hash the sorted JSON encoding of subject, pin, primary and companion
   identities by content, versioned scope including identity profile,
   contract ID, type, endpoints, relation and parameters. Exclude the case
   and role from this key. Persist all assessment rows and freeze the
   manifest before checking. Its SHA-256 is
   `701d4f8a41b05791808aaa6e186514828c3f569b5cc17fb9b623da31d2df61c1`.

## Inspection

Each atomic predicate is checked directly against verified artifacts.
Locations are one-based. Each inspection records the searched boundary,
slots, matching declarations and unresolved items. A positive match must
be unambiguous. Exhaustive inspection with no match justifies absence.
A relevant unresolved slot without a decisive witness yields indeterminacy.
Missing or changed artifacts preclude inspection. Empty environments in
identified services can be exhaustively inspected. A missing source
cannot be treated as an empty service.

### Compose

Use ruamel.yaml round-trip nodes for mapping and list environments.
For CALLS select service names in the expanded profile, uppercased with
hyphens changed to underscores and the suffix _ADDR. The resolved endpoint
identifies the target. A key alone cannot identify it. Accept a host,
host and port, or HTTP(S) authority. Identify a unique canonical host or
specified alias. For TeaStore DISCOVERS_VIA inspect REGISTRY_HOST against
registry names. Database hosts, ports published to the host, ordering,
proxies, broker bindings, application defaults and dynamic discovery
are excluded. Astronomy Shop scans the base file plus the full overlay.
Bare imports and simple braced names resolve recursively against the
pinned .env, including referenced host and port defaults. Only direct
assignments are supported. Do not consult the process environment.
Conflicting values for the same slot block that slot. Duplicate YAML
keys, selected mapping merges and malformed declarations prevent a clean
negative inspection. File-level parse errors lead to conservative abstention.

### Aspire

Use tree-sitter-c-sharp on the original Program.cs. Walk top-level
statements and unwind fluent invocation receivers into initializer order.
Use literal project names and unique local bindings. A single identifier
in a direct WithReference call on the source AddProject chain can witness
a declared project reference. Resolve infrastructure variables separately.
WithEnvironment and WaitFor do not count. Ignore callbacks, helper bodies
and separate post-initialization calls outside the bounded fragment.
Conditional declarations affecting the query, unresolved or reassigned
reference variables, dynamic arguments and syntax errors can prevent
exhaustive inspection. This static fragment does not implement compilation,
control flow analysis, resource discovery or custom extension behavior.

### Contracts and result state

Required predicates map presence to satisfaction and absence to violation.
Forbidden predicates reverse those verdicts. Indeterminate predicates
produce UNKNOWN. The only eligible compound form is mediation. Require
both named legs and, when specified, prohibit the direct relation. Evaluate
every obligation. Any violated conjunct decides violation, all satisfied
decide satisfaction, and every remaining combination is unknown. No
eligible contract has an alternative clause. The obligation array retains
each atomic inspection. For satisfied mediation PRESENT denotes the
complete pattern. For a violation or abstention the top-level state is
that of the first decisive obligation in contract order.

COMPLETE means all applicable inspections completed. INCOMPLETE records
open slots and may retain a decisive witness. INPUT_FAILURE records
artifact problems and UNSUPPORTED records unimplemented contract or parser
forms. The retained population stays visible in the verdict log. The
exclusion log also identifies any incomplete inspections. Study v1 had no
such failures. Unhandled execution errors abort before a new freeze.

## Post-hoc comparison

Verify the four output files, the frozen input manifest and every result
identity first. Read only Bounded, DECLARED, eligible rows for ECAC and
ECAC with certificates in completeness-v1/intent-aware-decisions.csv.
The archived manifest authenticates this table, input hashes and protocol.
Join by mutation, role and contract, checking system, contract predicate,
role acquisition, descriptor digest, locked revision, patch, service
scope and companion identity. Validate each ECAC scope against the
supplementary-v1 declaration-context-mapping identity projection. Only
mutation, role, contract, scope, acquisition and validation ID are used.
The opaque scope hash is checked by this mapping. It is not independently
recomputed. No observation snapshot or reference label is used.

Include missing, duplicate or incompatible identities in the unmatched
table. Require a bijection between independent query groups and archived
validation IDs and consistent repeated ratings for each collapsed group.
Report exceptions separately. There were no unmatched rows or grouping
exceptions. Preserve all ratings, including unknowns, in the paired table.
For each matched stratum and method compute definitive coverage as
(SATISFIED + VIOLATED) / n. Complete IEDC inputs divided by n give input
coverage. For each pair of methods report all nine cells, the diagonal
sum divided by n, the definitive diagonal divided by the jointly definitive
count, opposite definitive decisions, one-sided decisions and two unknowns.
An empty denominator gives an undefined rate. The difference log contains
each assessment with at least one unequal pair.

For distinct queries with variation in both sets of ratings, descriptive
Cohen's kappa is (observed agreement minus chance agreement) divided by
(1 minus chance agreement). Chance agreement is the sum of the products
of the corresponding marginal proportions. No label-based accuracy,
precision, recall, F1, hypothesis test or independence assumption is used.

## Reproduction and validity

Follow the [PowerShell sequence](../README.md). The independent checker
was committed at 12129ca and the pre-comparison freeze at f4fd23e. A
separate replay with only 17 primary files, the overlay, the original
pinned environment blob and the frozen manifest reproduced all independent
files byte for byte. The post-hoc comparison also reproduced all six files.

This byte comparison predates the monorepo migration. For a new checkout
use the separate replay directory in the README. Compare decision files,
summaries and paired tables directly. The execution record and hashes
derived from its Git revision reflect the new source path. The original
study-v1 directory remains the record of the independent experiment.

The experiment is retrospective. Shared specifications and role metadata
can induce correlated mistakes. ECAC used an archived projection of the
defaults while IEDC reads the original pinned file. The projected lines
were checked against that file. Scope alignment does not prove equivalent
implementations on untested syntax. Three systems and their deliberately
bounded predicates limit generalization. Shared baselines and similar
mutants remain dependent even after deduplication. A declaration cannot
establish invocation, live reachability or removal of executable behavior.
The comparison provides evidence of agreement within the studied boundary.
