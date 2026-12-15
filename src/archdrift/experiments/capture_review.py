"""Independent capture validation and optional post-capture detector diagnostics."""

import hashlib
import json
import re
from pathlib import Path

from archdrift.adapters.otel import OtelAdapter
from archdrift.analysis.normalize import CanonicalRelationCandidate, canonicalize_observation
from archdrift.experiments.corpus import PROFILE
from archdrift.experiments.otlp_capture import OtlpCaptureError
from archdrift.experiments.static_profile import load_non_runtime_evidence_profile
from archdrift.model.mutation import load_mutation_oracle


def validate_capture(path: Path, service: str) -> str:
    """Check raw OTLP integrity and workload service identity without any oracle."""
    raw = path.read_bytes()
    found = False
    try:
        for resource in json.loads(raw)["resourceSpans"]:
            names = {
                a["value"]["stringValue"]
                for a in resource["resource"]["attributes"]
                if a["key"] == "service.name"
            }
            for scope in resource["scopeSpans"]:
                for span in scope["spans"]:
                    for key, length in (("traceId", 32), ("spanId", 16)):
                        value = span[key]
                        if not re.fullmatch(rf"[a-fA-F0-9]{{{length}}}", value) or not int(
                            value, 16
                        ):
                            raise OtlpCaptureError(f"Invalid OTLP {key}")
                    if service in names and span.get("name"):
                        found = True
    except (KeyError, TypeError, ValueError) as exc:
        raise OtlpCaptureError("Malformed OTLP capture") from exc
    if not found:
        raise OtlpCaptureError(f"No named span from workload service {service}")
    return hashlib.sha256(raw).hexdigest()


def write_detector_outcome(root: Path, trace: Path, system: str, mutation: str) -> None:
    """Called after the independent execution record is durable. Never retry on a miss."""
    report: dict[str, object] = {"trace_sha256": hashlib.sha256(trace.read_bytes()).hexdigest()}
    try:
        profile = load_non_runtime_evidence_profile(root / PROFILE, subject_id=system)
        observations = OtelAdapter(trace, node_types=profile.node_types).collect()
        observed = sorted(
            {
                c.relation.identity
                for o in observations
                if isinstance(c := canonicalize_observation(o), CanonicalRelationCandidate)
            }
        )
        report["observed"] = observed
        oracle = load_mutation_oracle(root / "mutations" / system / f"{mutation}.yaml")
        report["checks"] = [
            {"operation": operation, "relation": edge, "observed": edge in observed}
            for operation, edges in (
                ("ADD_RELATION", oracle.expected_delta.added_relation_identities),
                ("REMOVE_RELATION", oracle.expected_delta.removed_relation_identities),
            )
            for edge in sorted(edges)
        ]
    except Exception as exc:
        report["detector_error"] = f"{type(exc).__name__}: {exc}"
    with trace.with_name("detector.json").open("x", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
