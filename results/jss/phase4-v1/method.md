# Phase 4 acquisition and verification

The intervention roster, three repeat selections, workload variation and retry policy are in `cases/jss/phase4-v1/protocol.yaml`. Selection preceded fresh capture. The protocol hash accompanies every attempt. The locked specification file is unchanged. The separate operations file records infrastructure failures and exclusions.

## Scope and denominators

The inventory has 32 unique interventions. Only the 16 Phase 3 extensions are eligible for fresh execution. The historical half uses the role-separated Phase 1 audit and its original evidence. Before use, verification rehashes the 231 Phase 3 inputs, verifies the specification lock and checks the original master manifest. No historical deployment is required. Historical cases retain their original observation scope and acquisition limitations. The versioned master adds only verified primary executions. Repeated runs, baselines, exclusions and controls are separate.

The target is 22 valid mutant executions across 16 new interventions. AS-M08, ES-M08 and TS-M10 have three planned executions each including the primary. Run numbers denote planned conditions. The attempt timestamps give chronological order and include time spent queued. Repetitions use fresh deployments and independent span identities. They share compatible baseline observations and are not independent paired samples. Repeated access to product 7 in one TeaStore session tests a small workload change without altering login, recommendation or profile requirements. Its additional baseline is exclusive to that condition.

## Compatibility

No old runtime trace is reused as a new baseline. The reasons for each system are in the protocol and baseline table. Each new pair is checked for its exact source pin, patch identity, profile, role, command environment, workload completion and OTLP content digest. Baseline entries in the eShop and TeaStore execution records include the owning case's patch fingerprint for identification. The baseline start records explicitly have no applied patch. Mutant provenance binds to the shared baseline's path and digest.

* TeaStore uses the pinned WARs, agent, database seed, startup script and the same collector. Only the affected Java service changes for TS-M07, TS-M08 and TS-M10. TS-M06 and TS-M09 use the original WARs. The shared baseline covers the six application services, database and collector. Only the variation adds the second product request. The web UI and authentication server spans must share a trace for login. The images, Java agent, service settings and their hashes are checked separately from conformance.
* eShop uses the same AppHost, HTTP launch mode, Alice login and checkout project, OpenTelemetry defaults and Aspire span export with a 1,000-span limit. The runner verifies the scenario, tool versions and the basket service span. The repeated cases use fresh persistent resources. Aspire's resource descriptions identify container image tags. Immutable image identities for every historical process cannot be recovered from those descriptions. The mobile gateway was reported as failed before the baseline workload. The storefront checkout does not traverse that gateway. Other transient states, including resources waiting during the pre-check, are retained in the attempt inventory. The protocol does not establish mobile reachability or exhaustive background processing.
* Astronomy Shop separates core checkout, the Envoy deployment and the Kafka/accounting deployment. All use the 3.1.0 checkout image by published digest because a local mutable tag referred to a previous build. Only AS-M07 and AS-M10 need different service binaries. AS-M09 mounts the pinned or patched template into the same proxy image. The post-start route table and live endpoint settings are collected independently from trace interpretation. Startup grace and Node probe allowances apply to both roles after the cold-start failure. The workload must return a nonempty order identifier and the requested item. No receipt delivery is assumed from a successful checkout.

## Interpretation and artifacts

`attempts.json` records execution identities, times, software, workload and raw file hashes. Failed attempts retain their reasons and captured files under the local source paths. Raw Compose, Aspire and process logs stay in the local runtime directory. The versioned evidence holds exact normalized OTLP bytes, execution and detector records, hashes and selected diagnostics. The local demonstration accounts are synthetic. No external publication is part of acquisition.

`observations.json` separates declarations, possible source interactions and runtime observations. The runtime diagnostic compares expected added relations against the collector output and preserves each unobserved addition. Relations observed only on one side are paired differences, not proof of introduction or removal. Missing spans are inconclusive. A successful workload neither verifies every activation path nor guarantees detector success. The locked source scope can miss code, including eShop OrderProcessor, which is outside the selected source roots. No new detector rules or revised labels were introduced.

Each negative control uses an independent positive declaration in a pinned source descriptor. These are scoped controls for AS-C007, ES-C006 and TS-C006 only. No absent runtime edge is used as a negative label. The three documentation-only controls independently reacquire deployment and source observations and compare canonical node and edge sets. They have no runtime claim.

## PowerShell

From the project root with the existing Python 3.12 virtual environment, run the following offline checks.

```powershell
& .\results\jss\phase4-v1\reproduce.ps1
```

The script lists the exact preparation, acquisition and verification commands. The separate `-Acquire` mode is for a prepared unfrozen workspace. It requires the locked subject checkouts, Docker Desktop with Linux containers, locally prepared TeaStore images and agent, Maven cache, .NET SDK, Aspire CLI, Node and Playwright dependencies, and Semgrep. It schedules profiles serially and resumes verified slots. Failed attempts need an explicit operational diagnosis. The interrupted execution used separate profile queues sharing one host. Queue failures were retried serially. The frozen result can be verified without restarting Docker or replaying any runtime experiment.

## Operational history

The `started` and `ended` timestamps reflect wall time including interruption and host queue delays. They are unsuitable for benchmarking. Attempts with expired queue deadlines never deployed a mutant. One baseline per verified profile was shared. Invalid attempts were kept beside their later attempts. The AS-M07 frontend build exceeded the command deadline, then finished exporting its layers. Its recorded log prefix and the final appended bytes have separate verified digests. The successful attempt reused those layers. The last AS-M08 attempt resolved the published address directly from its healthy container after an earlier port mismatch.

After teardown Docker reported no running containers. Two isolated networks from failed starts were empty but Docker returned `has active endpoints` on removal. These were `archdrift-astronomy-shop-as-m07-baseline-attempt-02` and `archdrift-astronomy-shop-as-m09-baseline`. Subsequent runs used independent networks. No daemon restart or global cleanup was performed.

All admitted Astronomy deployments use the same health probes and scenario, with longer startup grace, higher memory limits for payment, checkout and product catalog, and longer probe timeouts. The core retry waits for frontend TCP health before probing HTTP. This readiness wait was also applied to the proxy mutant. It does not change the route, checkout workload or observation family. `readiness.yaml` hashes are compared within each pair. Infra readiness does not measure request performance.

The Kafka baseline attempt 02 completed checkout after one HTTP 500. Its nonessential offset command timed out after checkout and image/deployment verification, before the runner could normalize the raw file. The original process failure and log are unchanged. A separate review verified 18 container image identities from retained Docker Compose events, merged 132 raw OTLP batches and validated the resulting checkout trace. `review.json` supplements `outcome.json`. No second workload was executed for that review. The original live binding dump was not persisted. The offset query targeted localhost but the broker listens on the named Kafka interface. Neither role provides a reliable receipt offset. The runner now uses the named listener and treats the query as auxiliary. Neither a receipt nor an absent publication can be inferred. ES-M10 provides an independent broker binding, but the captured OrderProcessor log contains no stock confirmation message.

The following PowerShell commands document the operational resumes in this workspace. They are historical commands for the specific failed attempts and are unnecessary for offline verification.

```powershell
python tools/execute_jss_phase4.py tea --only TS-M07 TS-M09 TS-M10 --retry "Queue timeout before deployment. Resume with exclusive use of the host."
python tools/execute_jss_phase4.py shop --only ES-M08 ES-M09 --retry "Host interruption and queue timeout before deployment. Resume serially."
python tools/execute_jss_phase4.py core --retry "Cold email and payment readiness delays. Extend startup grace and Node health timeout, with headroom for the payment probe in both roles."
python tools/execute_jss_phase4.py proxy --retry "Host interruption during database startup. Resume in isolated network after failed deployment cleanup."
python tools/execute_jss_phase4.py tea-extra --retry "The host queue expired before deployment. Reuse the verified variation baseline after clearing earlier deployments."
python tools/execute_jss_phase4.py full --retry "The checkout gRPC probe exceeded its health window. Increase probe memory headroom and timeout identically for both roles."
python tools/review_jss_phase4_capture.py
python tools/execute_jss_phase4.py full --only AS-M10
python tools/execute_jss_phase4.py core --retry "Frontend HTTP readiness expired during cold startup. Wait first for the unchanged TCP health check and allow 30 s for HTTP without changing the checkout scenario."
python tools/execute_jss_phase4.py core --only AS-M07 --retry "Compose timed out after 600 s copying node_modules. BuildKit subsequently finished exporting the isolated frontend image. Recheck using the completed build cache."
undefined
python tools/freeze_jss_phase4.py --progress
python tools/freeze_jss_phase4.py
python tools/freeze_jss_phase4.py --verify
```
