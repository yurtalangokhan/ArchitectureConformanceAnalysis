# Acquisition v2 · TeaStore TS-M11

The [suite](../../../cases/study/acquisition-v2/master-suite.yaml) contains **33 distinct mutations**. The [inventory](inventory.csv) includes 11 each for Astronomy Shop, eShop and TeaStore. It retains the 16 historical cases and all 16 primary extensions from [v1](../acquisition-v1/report.md). TS-M11 is the 17th extension. The new baseline, controls, retries and repetitions do not increase the mutation count.

## What changed

The [patch](../../../mutations/patches/teastore/TS-M11.patch) sets `AUTH_ADDR=http://auth:8080` on the image service at TeaStore revision `34b37f7e7be433ce72d5f9455e66922a13116749`. The experimental policy [TS-C011](../../../cases/study/acquisition-v2/teastore/contracts.yaml) forbids that direct dependency. The [protocol](../../../cases/study/acquisition-v2/protocol.yaml) targets a declaration, as in AS-M11 and ES-M11. Selection occurred after the 32 earlier outcomes were available and before this pair was captured.

## Execution

Both [attempts](attempts.json) passed independently of detection. A fresh baseline and one fresh mutant ran the standard TeaStore workload. Login, product 7, recommendation and authenticated profile each returned a final HTTP 200 in both runs. The web UI and authentication server spans for login shared a trace within each run.

| Role | Successful steps | Distinct trace and span ID pairs | Live image service binding |
|---|---:|---:|---|
| [Baseline](../../../evidence/study/acquisition-v2/teastore/runtime/tea/baseline/attempt-01/execution.json) | 4/4 | 1,848 | No AUTH_ADDR key |
| [Mutant](../../../evidence/study/acquisition-v2/teastore/runtime/tea/TS-M11-1/attempt-01/execution.json) | 4/4 | 1,700 | `http://auth:8080` |

The captures share no span identities. The images, six WARs, agent, collector, seed, startup script and other image service bindings matched. The baseline record carries the case patch digest for identification. Its start record has no applied patch. [Startup observations](../../../cases/study/acquisition-v2/operations.yaml) and the full capture intervals are retained. Span totals include startup and retries and cannot measure the effect of the intervention.

## Paired results

The [comparison](observations.json) uses the verified v1 non-runtime baseline at the same pin and expanded profile. Acquisition reused indexed findings for the five unchanged Java roots and resolved targets against the patched Compose configuration. The target appeared as a new declaration in both the non-runtime and fused views. No other relation changed in the reconstructed pair.

| Evidence claim for image → auth | Baseline ECAC | Mutant ECAC | Result within the compared inputs |
|---|---|---|---|
| Declared | UNKNOWN | VIOLATED | 1/1 expected addition confirmed in Compose |
| Potential source interaction | UNKNOWN | UNKNOWN | No new source interaction |
| Observed runtime interaction | UNKNOWN | UNKNOWN | 0/1 expected additions seen in the mutant trace |
| Structural | UNKNOWN | VIOLATED | The deployment declaration supplies the evidence |

The baseline verdict remains unknown without an exhaustive inventory for the policy. The matched descriptor and live binding establish a new declaration within this profile. The application code was unchanged and the workload did not exercise image administration. The trace diagnostic cannot establish that an HTTP request occurred or that one was impossible. These findings cover one pair and one experimental contract.

## Reproduction

Run `./results/study/acquisition-v2/reproduce.ps1` in PowerShell from the repository root with the project virtual environment installed. It verifies both releases, recomputes the paired observations and runs the tests and static checks offline. The [manifest](suite-manifest.json) preserves the original 32 records and adds the new case. The [release hashes](hashes.json) cover the addendum.

The acquisition used `tools/prepare_mutant.py --mutation TS-M11`, `tools/acquire_declarations.py --supplement` and `tools/execute_capture.py tea --supplement`. The freeze used `tools/freeze_supplement.py --freeze`. Fresh execution is disabled for the frozen release. Local Compose files, collector JSONL and process logs remain under `results/runtime/acquisition-v2/`. The versioned evidence includes their digests, merged OTLP, execution records and detector diagnostics.
