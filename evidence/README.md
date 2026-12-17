# Evidence map

Use the [role inventory](../results/study/evaluation-v1/evidence-inventory.csv) to find the exact inputs for a mutation. Select its baseline and mutant rows separately. The inventory records source acquisition, runtime paths, trace hashes, reused baselines and execution checks. Blank verification fields identify checks missing from the historical record.

| Inputs | Purpose |
|---|---|
| [Original captures](real/experiments/) | Historical snapshots, OTLP traces and execution records for the original mutations |
| [Original non-runtime inputs](real/non-runtime/) | Historical deployment and source observations |
| [Recovered baselines](study/baseline-v1/) | Role-separated baseline observations from the locked subjects |
| [Expanded source](study/ablation-v1/) | Source snapshots for the historical cohort under the expanded acquisition profile |
| [Extension campaign](study/acquisition-v1/) | Baselines, mutants, repeats, controls and failed attempts for the first extension |
| [TeaStore supplement](study/acquisition-v2/) | Independent TeaStore baseline and TS-M11 acquisition |
| [Declaration inventories](study/completeness-v1/README.md) | Recovered deployment descriptors tied to earlier acquisition hashes and pinned revisions |
| [Non-runtime fixtures](non-runtime/) and [runtime fixtures](runtime/) | Synthetic inputs for regression tests and the [fixture suite](../cases/suite.yaml) |

For example, [TS-M11](../cases/study/acquisition-v2/teastore/TS-M11.yaml) links the baseline and mutant evidence to its [oracle](../mutations/teastore/TS-M11.yaml). The [supplement report](../results/study/acquisition-v2/report.md) documents acquisition. The [TeaStore index](../results/teastore/README.md) places its result alongside the earlier interventions.

## Reuse and publication

- [Public metadata](study/public-metadata.json) lists original and distributed SHA-256 values for the two diagnostic logs, 15 launch records and two attempt indexes that contained a local Windows account name. Public copies use `<user>`. The attempt indexes also point to the current evidence directories. The recorded log digests in execution outcomes refer to the original bytes. No trace, observation, workload response, execution result or patch was redacted.
- Immutable acquisition protocols, locks and witness fingerprints retain their recorded identifiers. The [identifier mapping](../src/archdrift/experiments/recorded_paths.py) resolves them to the current checkout. See [verification details](../docs/reproduction.md#recorded-identifiers-and-public-paths).
- Clone with Git so the repository's [checkout rules](../.gitattributes) preserve the bytes expected by the [input hashes](../results/study/evaluation-v1/input-hashes.json).
- Keep the raw captures unchanged. The [trace selections](../results/study/evaluation-v1/derived/) are derived inputs, keyed by the original file digest.
- These benchmark records include test configuration values, request parameters, local paths, container identifiers and execution metadata. The recorded demonstration credentials are unsuitable for deployed systems. Offline verification requires no credentials.
- Keep local checkouts, captures, environment files and temporary builds outside the published inputs. Inspect any new capture for secrets and personal data before sharing it.

[Results](../results/README.md) · [Locked subjects](../cases/subjects.lock.yaml) · [Reproduction guide](../docs/reproduction.md)
