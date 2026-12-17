# ArchitectureDrift research engineering

Target Journal of Systems and Software with “Evidence-Completeness-Aware Architecture Conformance: A Deterministic Multi-Evidence Approach for Microservice Systems”. Apply principal engineering, architecture and empirical research judgment.

## Scope and preservation

- Work only on the requested phase. Stop at its acceptance criteria.
- The full study has 33 controlled mutations. OpenTelemetry Astronomy Shop has 6 existing and 5 new, .NET eShop has 5 existing and 6 new, and TeaStore has 5 existing and 6 new. Phase 1 covers only the 16 existing cases. Phase 4 v1 preserves the original 32-case roster. Phase 4 v2 adds TS-M11.
- Keep all locked upstream commits, the original 16 implementations, raw inputs, frozen observations, patches, execution records and historical reports intact. Never rerun those 16 runtime experiments. Prefer offline reanalysis. Keep versioned JSS outputs separate.
- Do not add systems, longitudinal studies, machine learning or LLM integration. LLM-based conformance is future work.
- Do not use destructive Git commands or push automatically.

## Evidence and scientific integrity

- Never fabricate, alter or selectively discard evidence. Retain missed detections and unexpected changes. Compute every metric from evidence and state denominators, unavailable inputs and attribution limits.
- Keep ground truth, acquisition, inference and evaluation independent. Never build observed graphs from reference models, oracles or expected outcomes. Validate execution independently of detector output.
- Separate baseline and mutant inputs, declared dependencies, potential source interactions and observed runtime interactions. Missing observations alone cannot establish absence or removal. Separate reference discrepancies from paired changes and pre-existing violations from newly observed or confirmed introductions.
- Distinguish historical replay, offline reanalysis, evidence reacquisition and fresh runtime execution. Reacquire missing baseline snapshots only from verified pins with the original profiles. Share only verified snapshots for identical profiles. Mark unreliable evidence unavailable.

## Engineering and verification

- Inspect existing code and identify reusable pieces first. Minimize changes and maximize scientific value. Follow SOLID, DRY, KISS, YAGNI, separation of concerns, dependency inversion and package boundaries.
- Reuse adapters, canonical graphs, evidence models, contract evaluators, mutation operations, runners and reporting. Avoid new frameworks, unnecessary abstractions, services and rewrites.
- Use Python 3.12+, typed interfaces, existing Pydantic conventions, deterministic iteration and platform-independent pathlib paths. Keep Windows PowerShell compatibility.
- Run targeted regressions, then `python -m pytest`, `python -m ruff check` and `python -m mypy src tests tools` with the project configuration. Report changed files, results, scientific implications, limitations and exact PowerShell reproduction commands.
