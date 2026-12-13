from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import time
from collections.abc import Sequence
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

import yaml

from archdrift.experiments.otlp_capture import merge_otlp_json_lines, relation_present
from archdrift.experiments.subjects import load_subject_lock
from archdrift.model.graph import NodeType
from archdrift.model.mutation import load_mutation_oracle

SERVICES = ("registry", "persistence", "auth", "image", "recommender", "webui")
MUTATED_SERVICE = {
    "TS-M01": "auth",
    "TS-M02": "auth",
    "TS-M03": "recommender",
    "TS-M04": "image",
    "TS-M05": "persistence",
}
OBSERVED_MUTATIONS = {"TS-M01", "TS-M03", "TS-M05"}
COMPOSE = Path("examples/docker/docker-compose_default.yaml")
COLLECTOR_IMAGE = (
    "ghcr.io/open-telemetry/opentelemetry-collector-releases/"
    "opentelemetry-collector-contrib:0.160.0"
)


def command(args: Sequence[str], cwd: Path, *, capture: bool = False) -> str:
    print("$", *args, flush=True)
    return subprocess.run(
        args, cwd=cwd, check=True, text=True, encoding="utf-8",
        errors="replace", stdout=subprocess.PIPE if capture else None,
    ).stdout or ""


def hash_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def bind(source: Path, target: str, *, read_only: bool = True) -> dict[str, object]:
    return {
        "type": "bind", "source": source.as_posix(), "target": target,
        "read_only": read_only,
    }


def war_path(workspace: Path, service: str) -> Path:
    artifact = f"tools.descartes.teastore.{service}"
    return workspace / "services" / artifact / "target" / f"{artifact}.war"


def configure(
    root: Path, workspace: Path, output: Path, *, mutation: str, variant: str, base_image: str,
    db_image: str,
) -> dict[str, str]:
    baseline = root / "subjects" / "teastore"
    agent = root / "workspaces" / "tools" / "opentelemetry-javaagent-2.34.0.jar"
    if not agent.is_file():
        raise FileNotFoundError(agent)
    wars = {name: war_path(baseline, name) for name in SERVICES}
    if variant == "mutant":
        name = MUTATED_SERVICE[mutation]
        maven = shutil.which("mvn")
        if maven is None:
            raise RuntimeError("Maven is missing from PATH.")
        cache = root / "workspaces" / "tools" / "teastore-maven"
        command([
            maven, "-B", f"-Dmaven.repo.local={cache}", "-DskipTests",
            "-Dcheckstyle.skip=true", "-Ddocker.skip=true",
            "-pl", f"services/tools.descartes.teastore.{name}", "-am", "package",
        ], workspace)
        wars[name] = war_path(workspace, name)

    document = yaml.safe_load((workspace / COMPOSE).read_bytes())
    services = document["services"]
    startup_source = (
        baseline / "utilities" / "tools.descartes.teastore.dockerbase" / "start.sh"
    )
    startup = output / "teastore-start.sh"
    startup.write_bytes(startup_source.read_bytes().replace(b"\r\n", b"\n"))
    seed_source = (
        baseline / "utilities" / "tools.descartes.teastore.database" / "setupData.sql"
    )
    seed_data = output / "teastore-seed.sql"
    seed_data.write_bytes(b"USE teadb;\n" + seed_source.read_bytes())
    services["db"].pop("ports", None)
    services["db"]["image"] = db_image
    services["db"].setdefault("environment", {})["MYSQL_INITDB_SKIP_TZINFO"] = "1"
    services["db"].setdefault("volumes", []).append(
        bind(seed_data, "/docker-entrypoint-initdb.d/setup_1.sql")
    )
    for name, war in wars.items():
        settings = services[name]
        settings["image"] = base_image
        settings["command"] = [
            "/bin/sh", "-c",
            "java -jar /usr/local/tomcat/bin/dockermemoryconfigurator.jar "
            "$${TOMCAT_HEAP_MEM_PERCENTAGE}; "
            "/bin/bash /teastore-start.sh && exec /usr/local/tomcat/bin/catalina.sh run",
        ]
        settings["ports"] = ["127.0.0.1::8080"] if name in {"webui", "recommender"} else []
        settings.setdefault("environment", {}).update({
            "JAVA_TOOL_OPTIONS": "-javaagent:/otel/agent.jar",
            "OTEL_SERVICE_NAME": name,
            "OTEL_EXPORTER_OTLP_ENDPOINT": "http://otel:4318",
            "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
            "OTEL_METRICS_EXPORTER": "none",
            "OTEL_LOGS_EXPORTER": "none",
            "OTEL_BSP_SCHEDULE_DELAY": "1000",
        })
        settings["volumes"] = [
            bind(war, f"/usr/local/tomcat/webapps/{war.name}"),
            bind(agent, "/otel/agent.jar"),
            bind(startup, "/teastore-start.sh"),
        ]
    collector = output / "collector.yaml"
    collector.write_text(
        "receivers:\n  otlp:\n    protocols:\n      http:\n        endpoint: 0.0.0.0:4318\n"
        "exporters:\n  file:\n    path: /capture/traces.otlp.jsonl\n    flush_interval: 1s\n"
        "service:\n  pipelines:\n    traces:\n      receivers: [otlp]\n      exporters: [file]\n",
        encoding="utf-8",
    )
    services["otel"] = {
        "image": COLLECTOR_IMAGE,
        "command": ["--config=/capture-config.yaml"],
        "volumes": [
            bind(collector, "/capture-config.yaml"), bind(output, "/capture", read_only=False),
        ],
    }
    (output / "compose.yaml").write_text(yaml.safe_dump({"services": services}), encoding="utf-8")
    inputs = {**wars, "javaagent": agent, "startup_script": startup, "seed_data": seed_data}
    return {name: hash_file(path) for name, path in inputs.items()}


def exercise(webui: str, recommender: str) -> list[dict[str, object]]:
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    webapp = f"http://{webui}/tools.descartes.teastore.webui"
    login = Request(webapp + "/loginAction?" + urlencode({
        "username": "user1", "password": "password",
    }), data=b"", method="POST")
    deadline = time.monotonic() + 420
    while True:
        try:
            with client.open(webapp + "/login", timeout=10):
                pass
            with client.open(login, timeout=30) as response:
                path = urlsplit(response.geturl()).path
                if not path.endswith(("/login", "/error")):
                    response.read()
                    login_observation = {"action": "login", "status": response.status, "path": path}
                    break
                if time.monotonic() >= deadline:
                    raise ValueError(f"TeaStore login failed at {path}")
        except OSError:
            if time.monotonic() >= deadline:
                raise
        time.sleep(5)

    observations: list[dict[str, object]] = [login_observation]
    for label, request in (
        ("product", Request(webapp + "/product?id=7")),
        ("recommend", Request(
            f"http://{recommender}/tools.descartes.teastore.recommender/rest/recommend?uid=1",
            data=b"[]", headers={"Content-Type": "application/json"}, method="POST",
        )),
        ("profile", Request(webapp + "/profile")),
    ):
        with client.open(request, timeout=45) as response:
            response.read()
            path = urlsplit(response.geturl()).path
            if path.endswith("/error"):
                raise ValueError(f"TeaStore {label} failed at {path}")
            if label == "profile" and not path.endswith("/profile"):
                raise ValueError("TeaStore did not return the authenticated profile.")
            observations.append({"action": label, "status": response.status, "path": path})
    return observations


def check_trace(root: Path, trace: Path, *, mutation: str, variant: str) -> bool:
    oracle = load_mutation_oracle(root / "mutations" / "teastore" / f"{mutation}.yaml")
    (edge,) = oracle.expected_delta.added_relation_identities
    source, relation, target = edge
    nodes = dict.fromkeys(SERVICES, NodeType.SERVICE)
    # The Java agent can omit the Jersey POST client span. Correlated server
    # spans verify login execution while the mutation still uses OtelAdapter.
    routes = {
        "webui": ("/tools.descartes.teastore.webui/loginAction", "302"),
        "auth": ("/tools.descartes.teastore.auth/rest/useractions/login", "200"),
    }
    login_traces: dict[str, set[str]] = {service: set() for service in routes}
    for resource in json.loads(trace.read_bytes())["resourceSpans"]:
        service = next(
            (attribute["value"]["stringValue"] for attribute in resource["resource"]["attributes"]
             if attribute["key"] == "service.name"),
            None,
        )
        if service not in routes:
            continue
        route, status = routes[service]
        for scope in resource["scopeSpans"]:
            for span in scope["spans"]:
                if span["kind"] not in (2, "SPAN_KIND_SERVER"):
                    continue
                attributes = {item["key"]: item["value"] for item in span["attributes"]}
                if (
                    attributes.get("http.route", {}).get("stringValue") == route
                    and str(attributes.get("http.response.status_code", {}).get("intValue"))
                    == status
                ):
                    login_traces[service].add(span["traceId"])
    if not login_traces["webui"] & login_traces["auth"]:
        raise ValueError("TeaStore trace does not contain the login workload's auth call.")
    actual = relation_present(
        trace_file=trace, node_types=nodes, source=source, relation=relation, target=target,
    )
    expected = variant == "mutant" and mutation in OBSERVED_MUTATIONS
    if actual != expected:
        raise ValueError(f"{source} {relation} {target}: expected {expected}, observed {actual}")
    print(f"[OK] {source} {relation} {target} = {actual}")
    return actual


def main() -> None:
    parser = argparse.ArgumentParser(description="Acquire real TeaStore OTLP trace evidence.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--mutation", required=True, choices=MUTATED_SERVICE)
    parser.add_argument("--variant", required=True, choices=("baseline", "mutant"))
    parser.add_argument("--base-image", required=True)
    parser.add_argument("--db-image", required=True)
    args = parser.parse_args()
    root = args.project_root.resolve()
    system = "teastore"
    baseline = root / "subjects" / system
    workspace = baseline if args.variant == "baseline" else (
        root / "workspaces" / "mutants" / system / args.mutation
    )
    lock = load_subject_lock(root / "cases" / "subjects.lock.yaml")
    (subject,) = [entry for entry in lock.subjects if entry.id == system]
    patch = root / "mutations" / "patches" / system / f"{args.mutation}.patch"
    if command(["git", "rev-parse", "HEAD"], workspace, capture=True).strip() != subject.commit:
        raise ValueError("TeaStore workspace does not match the locked commit.")
    if args.variant == "baseline":
        if command(["git", "status", "--porcelain"], workspace, capture=True).strip():
            raise ValueError("TeaStore baseline workspace is dirty.")
    else:
        if command(["git", "diff", "--cached", "--name-only"], workspace, capture=True).strip():
            raise ValueError("TeaStore mutant has staged changes.")
        if command(
            ["git", "ls-files", "--others", "--exclude-standard"], workspace, capture=True,
        ).strip():
            raise ValueError("TeaStore mutant has unexpected untracked files.")
        record_file = root / "workspaces" / "records" / system / f"{args.mutation}.json"
        prepared = json.loads(record_file.read_bytes())
        difference = command(["git", "diff", "--binary", "--no-ext-diff", "--"],
                             workspace, capture=True)
        if (prepared["patch_sha256"] != hash_file(patch)
                or prepared["baseline_commit"] != subject.commit
                or Path(prepared["workspace"]).resolve() != workspace.resolve()
                or prepared["applied_diff_sha256"]
                != hashlib.sha256(difference.encode("utf-8")).hexdigest()):
            raise ValueError("TeaStore mutant does not match its preparation record.")
        command(["git", "apply", "--reverse", "--check", str(patch)], workspace)

    output = root / "results" / "runtime" / "raw" / system / args.mutation / args.variant
    record_path = output / "execution.json"
    if record_path.is_file():
        record = json.loads(record_path.read_bytes())
        if hash_file(output / "traces.otlp.json") != record["trace_sha256"]:
            raise ValueError("Existing TeaStore trace hash mismatch.")
        print(f"[REUSE] {output}")
        return
    output.mkdir(parents=True, exist_ok=False)
    trace = output / "traces.otlp.json"
    shared = output.parent.parent / "TS-M01" / "baseline"
    if args.variant == "baseline" and args.mutation != "TS-M01":
        record = json.loads((shared / "execution.json").read_bytes())
        evidence = shared / trace.name
        if hash_file(evidence) != record["trace_sha256"]:
            raise ValueError("Shared TeaStore baseline trace hash mismatch.")
        check_trace(root, evidence, mutation=args.mutation, variant=args.variant)
        shutil.copyfile(evidence, trace)
        record.update(mutation_id=args.mutation, patch_sha256=hash_file(patch),
                      reused_from=shared.relative_to(root).as_posix())
        with record_path.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
        print(f"[REUSE] {shared}")
        return
    hashes = configure(
        root, workspace, output, mutation=args.mutation, variant=args.variant,
        base_image=args.base_image, db_image=args.db_image,
    )
    project = f"archdrift-{system}-{args.mutation.lower()}-{args.variant}"
    compose = ["docker", "compose", "-p", project, "-f", str(output / "compose.yaml")]
    try:
        command([*compose, "up", "-d"], workspace)
        webui = command([*compose, "port", "webui", "8080"], workspace, capture=True).strip()
        recommender = command(
            [*compose, "port", "recommender", "8080"], workspace, capture=True,
        ).strip()
        workload = exercise(webui, recommender)
        time.sleep(8)
    finally:
        command([*compose, "down"], workspace)

    merge_otlp_json_lines(source=output / "traces.otlp.jsonl", destination=trace)
    actual = check_trace(root, trace, mutation=args.mutation, variant=args.variant)
    with record_path.open("x", encoding="utf-8") as stream:
        json.dump({
            "baseline_commit": subject.commit, "system_id": system, "mutation_id": args.mutation,
            "variant": args.variant, "patch_sha256": hash_file(patch),
            "trace_sha256": hash_file(trace), "compose_sha256": hash_file(output / "compose.yaml"),
            "inputs_sha256": hashes, "workload": workload, "runtime_relation_detected": actual,
        }, stream, indent=2)
        stream.write("\n")
    print(f"[OK] {output}")


if __name__ == "__main__":
    main()
