# Evidence map

Use the [role inventory](../results/jss/phase5-v1/evidence-inventory.csv) to find the exact inputs for a mutation. Select its baseline and mutant rows separately. The inventory records source acquisition, runtime paths, trace hashes, reused baselines and execution checks. Blank verification fields identify checks missing from the historical record.

| Inputs | Purpose |
|---|---|
| [Original captures](real/experiments/) | Historical snapshots, OTLP traces and execution records for the original mutations |
| [Original non-runtime inputs](real/non-runtime/) | Historical deployment and source observations |
| [Recovered baselines](jss/phase1-v1/) | Role-separated baseline observations from the locked subjects |
| [Expanded source](jss/phase3-v1/) | Source snapshots for the historical cohort under the expanded acquisition profile |
| [Extension campaign](jss/phase4-v1/) | Baselines, mutants, repeats, controls and failed attempts for the first extension |
| [TeaStore supplement](jss/phase4-v2/) | Independent TeaStore baseline and TS-M11 acquisition |
| [Declaration inventories](jss/phase6-v1/README.md) | Recovered deployment descriptors tied to earlier acquisition hashes and pinned revisions |
| [Non-runtime fixtures](non-runtime/) and [runtime fixtures](runtime/) | Synthetic inputs for regression tests and the [fixture suite](../cases/suite.yaml) |

For example, [TS-M11](../cases/jss/phase4-v2/teastore/TS-M11.yaml) links the baseline and mutant evidence to its [oracle](../mutations/teastore/TS-M11.yaml). The [supplement report](../results/jss/phase4-v2/report.md) documents acquisition. The [TeaStore index](../results/teastore/README.md) places its result alongside the earlier interventions.

## Reuse and publication

- Clone with Git so the repository's [checkout rules](../.gitattributes) preserve the bytes expected by the [input hashes](../results/jss/phase5-v1/input-hashes.json).
- Keep the raw captures unchanged. The [trace selections](../results/jss/phase5-v1/derived/) are derived inputs, keyed by the original file digest.
- These benchmark records include test configuration values, request parameters, local paths, container identifiers and execution metadata. The recorded demonstration credentials are unsuitable for deployed systems. Offline verification requires no credentials.
- Keep local checkouts, captures, environment files and temporary builds outside the published inputs. Inspect any new capture for secrets and personal data before sharing it.

[Results](../results/README.md) · [Locked subjects](../cases/subjects.lock.yaml) · [Reproduction guide](../docs/reproduction.md)
