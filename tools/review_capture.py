"""Complete the interrupted Kafka baseline offline. Keep all original attempt bytes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from execute_capture import LOCAL, ROOT, now, write
from freeze_acquisition import put, read
from run_astronomy_runtime import CHECKOUT_IMAGE

from archdrift.experiments.acquisition import (
    TRACE,
    attempt_outcome,
    sha,
    verify_execution,
    verify_inputs,
)
from archdrift.experiments.capture_review import validate_capture, write_detector_outcome
from archdrift.experiments.otlp_capture import merge_otlp_json_lines


def main() -> None:
    verify_inputs(ROOT)
    attempt = LOCAL / "full/baseline/attempt-02"
    raw = attempt / "raw"
    start = read(attempt / "start.json")
    original = read(attempt / "outcome.json")
    log = (attempt / "run.log").read_text(encoding="utf-8", errors="replace")
    events = attempt / "docker-events.jsonl"
    if (
        original["valid"]
        or start["role"] != "baseline"
        or start["mutation"] != "AS-M10"
        or original["log_sha256"] != sha(attempt / "run.log")
        or start["runner_sha256"] != sha(attempt / "runner.py.txt")
        or any(sha(raw / k) != v for k, v in original["hashes"].items())
        or not all(
            marker in log
            for marker in (
                "[OK] kafka healthy",
                "[OK] checkout healthy",
                "[OK] frontend ready",
                "[OK] deterministic checkout completed after 2 attempt(s)",
                "subprocess.TimeoutExpired:",
                "kafka-get-offsets.sh",
                "timed out after 60 seconds",
            )
        )
    ):
        raise ValueError("Cannot verify completion before the auxiliary timeout")
    images: dict[str, str] = {}
    for line in events.read_bytes().splitlines():
        event = json.loads(line)
        a = event["Actor"]["Attributes"]
        if a["com.docker.compose.project"] != "archdrift-astronomy-shop-as-m10-baseline-attempt-02":
            raise ValueError("Unexpected Docker project")
        name = a["com.docker.compose.service"]
        if name == "checkout" and a["image"] != CHECKOUT_IMAGE:
            raise ValueError("Unexpected checkout image")
        if event["Action"] == "destroy":
            if name in images or f"Container {name}  Started" not in log:
                raise ValueError(f"Unexpected service {name}")
            images[name] = a["com.docker.compose.image"]
    if (
        len(images) != 18
        or not {"accounting", "checkout", "kafka", "frontend", "otel-collector"} <= images.keys()
    ):
        raise ValueError("Incomplete deployment identities")
    with TemporaryDirectory(dir=attempt) as folder:
        trace = Path(folder) / TRACE
        lines = merge_otlp_json_lines(source=raw / "traces.otlp.jsonl", destination=trace)
        digest = validate_capture(trace, "checkout")
        put(raw / TRACE, trace.read_bytes())
        record = {
            "mutation_id": start["mutation"],
            "system_id": start["system"],
            "variant": start["role"],
            "baseline_commit": start["commit"],
            "patch_sha256": None,
            "applied_diff_sha256": None,
            "trace_sha256": digest,
            "raw_trace_sha256": original["hashes"]["traces.otlp.jsonl"],
            "execution_valid": True,
            "records": lines,
            "images": images,
            "compose": "full",
            "collector_sha256": sha(ROOT / "runtime/astronomy/otelcol-capture.yml"),
            "workload": {"scenario": "checkout", "passed": True},
            "postprocessing": (
                "Offline OTLP merge after diagnostic timeout. Image IDs from Compose "
                "container events. Live environment dump unavailable."
            ),
            "offsets": None,
        }
        put(raw / "execution.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
        write_detector_outcome(ROOT, trace, start["system"], start["mutation"])
        put(raw / "detector.json", trace.with_name("detector.json").read_bytes())
    hashes = {p.name: sha(p) for p in raw.iterdir() if p.is_file()}
    verify_execution(ROOT, raw, start, hashes)
    if not (attempt / "review.json").exists():
        write(
            attempt / "review.json",
            {
                **original,
                "valid": True,
                "reason": None,
                "hashes": hashes,
                "runner_outcome": original,
                "reviewed": now(),
                "events_sha256": sha(events),
                "diagnostic_failure": (
                    "Kafka offsets command exceeded 60 s after workload and deployment checks"
                ),
            },
        )
    if attempt_outcome(attempt)["hashes"] != hashes:
        raise ValueError("Offline review changed")
    print(f"Recovered {lines} OTLP records, {len(images)} deployment image identities, {digest}")


if __name__ == "__main__":
    main()
