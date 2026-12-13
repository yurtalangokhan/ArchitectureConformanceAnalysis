from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

TraceId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
SpanId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]
SpanKind = Literal["Internal", "Server", "Client", "Producer", "Consumer"]

SPAN_KINDS: dict[SpanKind, int] = {
    "Internal": 1,
    "Server": 2,
    "Client": 3,
    "Producer": 4,
    "Consumer": 5,
}
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class AspireSpan(BaseModel):
    trace_id: TraceId = Field(alias="traceId")
    span_id: SpanId = Field(alias="spanId")
    parent_span_id: SpanId | None = Field(None, alias="parentSpanId")
    kind: SpanKind
    name: str
    source: str = Field(min_length=1)
    destination: str | None = None
    timestamp: datetime
    duration_ms: int = Field(alias="durationMs", ge=0)
    attributes: dict[str, str]


def convert_spans(source: Path, destination: Path, *, resources: Path | None = None) -> int:
    """Convert the Aspire CLI span list used by the eShop smoke run into OTLP JSON."""
    spans = TypeAdapter(list[AspireSpan]).validate_json(source.read_bytes())
    if not spans:
        raise ValueError("Aspire span capture is empty.")

    endpoints: dict[tuple[str | None, str], set[str]] = defaultdict(set)
    if resources is not None:
        for resource in json.loads(resources.read_bytes())["resources"]:
            for endpoint in resource["urls"]:
                url = urlsplit(endpoint["url"])
                if url.port is not None:
                    endpoints[url.hostname, str(url.port)].add(resource["displayName"])

    servers: dict[tuple[str, str], set[str]] = defaultdict(set)
    for span in spans:
        if span.kind == "Server" and span.parent_span_id:
            servers[span.trace_id, span.parent_span_id].add(span.source)

    by_service: dict[str, list[dict[str, object]]] = defaultdict(list)
    for span in spans:
        elapsed = span.timestamp - EPOCH
        start_ns = ((elapsed.days * 86400 + elapsed.seconds) * 1_000_000
                    + elapsed.microseconds) * 1000
        attributes = dict(span.attributes)
        peers = servers.get((span.trace_id, span.span_id), set()) - {span.source}
        if span.kind == "Client" and len(peers) == 1 and "peer.service" not in attributes:
            attributes.setdefault("service.peer.name", next(iter(peers)))
        if "messaging.system" in attributes and span.destination:
            address = attributes.get("server.address")
            port = attributes.get("server.port", "")
            if endpoints.get((address, port)) == {span.destination}:
                attributes.setdefault("service.peer.name", span.destination)

        result: dict[str, object] = {
            "traceId": span.trace_id,
            "spanId": span.span_id,
            "name": span.name,
            "kind": SPAN_KINDS[span.kind],
            "startTimeUnixNano": str(start_ns),
            "endTimeUnixNano": str(start_ns + span.duration_ms * 1_000_000),
            "attributes": [
                {"key": key, "value": {"stringValue": value}}
                for key, value in sorted(attributes.items())
            ],
        }
        if span.parent_span_id is not None:
            result["parentSpanId"] = span.parent_span_id
        by_service[span.source].append(result)

    document = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": service}}]
                },
                "scopeSpans": [{"spans": service_spans}],
            }
            for service, service_spans in sorted(by_service.items())
        ]
    }
    with destination.open("x", encoding="utf-8") as output:
        json.dump(document, output, indent=2)
        output.write("\n")
    return len(spans)


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert Aspire CLI spans to OTLP JSON.")
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--resources", type=Path)
    arguments = parser.parse_args()
    count = convert_spans(arguments.source, arguments.destination, resources=arguments.resources)
    print(f"Converted {count} spans to {arguments.destination}")


if __name__ == "__main__":
    main()
