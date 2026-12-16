from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from pathlib import Path

from archdrift.experiments.astronomy_runtime_profile import (
    AstronomyComposeMode,
    AstronomyWorkload,
    require_astronomy_runtime_profile,
)
from archdrift.experiments.capture_review import validate_capture, write_detector_outcome
from archdrift.experiments.corpus import require_fresh_case
from archdrift.experiments.otlp_capture import (
    merge_otlp_json_lines,
)
from archdrift.experiments.runtime_execution import (
    RuntimeExecutionRecord,
    RuntimeVariant,
    prepare_runtime_execution,
)
from archdrift.experiments.subjects import load_subject_lock

ASTRONOMY_VERSION = "3.1.0"
ASTRONOMY_SYSTEM_ID = "astronomy-shop"
FRONTEND_CONTAINER_PORT = 8080

CHECKOUT_IMAGE = (
    "ghcr.io/open-telemetry/demo@sha256:"
    "d4448ff541290fc57cca71d4bfd35d522959edf62a8bb55158467583f9fad4e2"
)

FRONTEND_URL = "http://localhost:8080"

PRODUCT_ID = "0PUK6V6EV0"

CHECKOUT_PERSON = {
    "email": "archdrift@example.com",
    "address": {
        "streetAddress": ("1600 Amphitheatre Parkway"),
        "zipCode": "94043",
        "city": "Mountain View",
        "state": "CA",
        "country": "United States",
    },
    "userCurrency": "USD",
    "creditCard": {
        "creditCardNumber": ("4432-8015-6152-0454"),
        "creditCardExpirationMonth": 1,
        "creditCardExpirationYear": 2039,
        "creditCardCvv": 672,
    },
}


class AstronomyRuntimeError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=("Run the Astronomy Shop " "ArchitectureDrift runtime slice.")
    )

    parser.add_argument("--capture-dir", type=Path)
    parser.add_argument(
        "--mutation",
        required=True,
    )

    parser.add_argument(
        "--variant",
        required=True,
        choices=tuple(item.value for item in RuntimeVariant),
    )

    parser.add_argument(
        "--replace-mutant",
        action="store_true",
    )

    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
    )

    return parser.parse_args()


def run_command(
    command: list[str],
    *,
    cwd: Path,
    environment: Mapping[
        str,
        str,
    ],
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    print(
        "$",
        " ".join(command),
    )

    process = subprocess.run(
        command,
        timeout=120 if "down" in command else 600,
        cwd=cwd,
        env=dict(environment),
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    if check and process.returncode != 0:
        raise AstronomyRuntimeError("Command failed: " + " ".join(command))

    return process


def resolve_frontend_url(
    *,
    compose: list[str],
    cwd: Path,
    environment: Mapping[str, str],
    timeout_seconds: int = 60,
) -> str:
    deadline = time.monotonic() + timeout_seconds

    while time.monotonic() < deadline:
        identity = subprocess.check_output(
            [*compose, "ps", "--quiet", "frontend"], cwd=cwd,
            env=dict(environment), encoding="utf-8", timeout=30,
        ).strip()
        if not identity:
            time.sleep(1)
            continue
        process = subprocess.run(
            ["docker", "port", identity, str(FRONTEND_CONTAINER_PORT)],
            timeout=30,
            cwd=cwd,
            env=dict(environment),
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

        if process.returncode == 0:
            for line in process.stdout.splitlines():
                endpoint = line.strip()

                if not endpoint:
                    continue

                _, separator, port_text = endpoint.rpartition(":")

                if separator and port_text.isdigit():
                    frontend_url = f"http://127.0.0.1:{port_text}"

                    print("[OK] frontend endpoint " f"resolved: {frontend_url}")

                    return frontend_url

        time.sleep(1)

    raise AstronomyRuntimeError("Could not resolve frontend host port.")


def wait_for_container_health(
    *,
    container_name: str,
    cwd: Path,
    environment: Mapping[str, str],
    timeout_seconds: int = 600,
) -> None:
    deadline = time.monotonic() + timeout_seconds

    last_status: str | None = None

    while time.monotonic() < deadline:
        process = subprocess.run(
            [
                "docker",
                "inspect",
                container_name,
                "--format",
                "{{if .State.Health}}" "{{.State.Health.Status}}" "{{else}}none{{end}}",
            ],
            timeout=30,
            cwd=cwd,
            env=dict(environment),
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

        if process.returncode != 0:
            time.sleep(5)
            continue

        status = process.stdout.strip()

        if status != last_status:
            print("[INFO] " f"{container_name} health=" f"{status or 'unknown'}")
            last_status = status

        if status == "healthy":
            print("[OK] " f"{container_name} healthy")
            return

        if status == "unhealthy":
            print("[ERROR] " f"{container_name} became unhealthy.")

            subprocess.run(
                [
                    "docker",
                    "inspect",
                    container_name,
                    "--format",
                    "{{json .State.Health}}",
                ],
                timeout=30,
                cwd=cwd,
                env=dict(environment),
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

            subprocess.run(
                [
                    "docker",
                    "logs",
                    "--tail",
                    "200",
                    container_name,
                ],
                timeout=30,
                cwd=cwd,
                env=dict(environment),
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

            raise AstronomyRuntimeError(f"{container_name} became unhealthy.")

        time.sleep(5)

    raise AstronomyRuntimeError(
        f"{container_name} did not become healthy " f"within {timeout_seconds}s."
    )


def wait_for_frontend(
    *,
    frontend_url: str,
    timeout_seconds: int = 300,
) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_error = ""

    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(
                frontend_url,
                timeout=30,
            ) as response:
                if 200 <= response.status < 500:
                    print("[OK] frontend ready")
                    return

        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            http.client.HTTPException,
        ) as exc:
            if str(exc) != last_error:
                last_error = str(exc)
                print(f"[WAIT] frontend HTTP readiness: {last_error}")

        time.sleep(2)

    raise AstronomyRuntimeError("Astronomy frontend did not " "become ready.")


def post_json(
    *,
    url: str,
    payload: dict[
        str,
        object,
    ],
) -> None:
    body = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "baggage": ("synthetic_request=true," "archdrift.runtime=true"),
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            if not (200 <= response.status < 300):
                raise AstronomyRuntimeError(
                    "Unexpected HTTP status: " f"{response.status}"
                )
            if url.endswith("/checkout"):
                order = json.loads(response.read())
                if not order.get("orderId") or not any(
                    item["item"]["productId"] == PRODUCT_ID for item in order.get("items", [])
                ):
                    raise AstronomyRuntimeError("Checkout did not return the purchased item.")

    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise AstronomyRuntimeError(f"HTTP {exc.code}: " f"{body_text[:500]}") from exc

    except (
        urllib.error.URLError,
        TimeoutError,
        ConnectionError,
        http.client.HTTPException,
    ) as exc:
        raise AstronomyRuntimeError(
            "HTTP request failed: " f"{type(exc).__name__}: {exc}"
        ) from exc


def run_checkout(
    *,
    frontend_url: str,
    mutation_id: str,
    variant: RuntimeVariant,
    timeout_seconds: int = 120,
) -> None:
    deadline = time.monotonic() + timeout_seconds

    attempt = 0
    last_error: Exception | None = None

    while time.monotonic() < deadline:
        attempt += 1

        user_id = (
            "archdrift-" f"{mutation_id.lower()}-" f"{variant.value}-" f"{attempt:02d}"
        )

        try:
            post_json(
                url=(frontend_url + "/api/cart"),
                payload={
                    "item": {
                        "productId": PRODUCT_ID,
                        "quantity": 1,
                    },
                    "userId": user_id,
                },
            )

            checkout: dict[str, object] = dict(CHECKOUT_PERSON)

            checkout["userId"] = user_id

            post_json(
                url=(frontend_url + "/api/checkout"),
                payload=checkout,
            )

            print(
                "[OK] deterministic "
                "checkout completed "
                f"after {attempt} "
                "attempt(s)"
            )

            return

        except AstronomyRuntimeError as exc:
            last_error = exc

            print("[WAIT] checkout attempt " f"{attempt} failed: " f"{exc}")

            time.sleep(5)

    raise AstronomyRuntimeError(
        "Checkout workload did not "
        "succeed within "
        f"{timeout_seconds}s. "
        f"Last error: {last_error}"
    )


def prepared_capture(
    root: Path, mid: str, variant: RuntimeVariant, output: Path
) -> RuntimeExecutionRecord:
    system = ASTRONOMY_SYSTEM_ID
    lock = load_subject_lock(root / "cases/subjects.lock.yaml")
    pin = next(s.commit for s in lock.subjects if s.id == system)
    workspace = root / "subjects" / system
    patch_hash = diff_hash = None
    if variant == RuntimeVariant.MUTANT:
        workspace = root / "workspaces/mutants" / system / mid
        patch = root / "mutations/patches" / system / f"{mid}.patch"
        record = json.loads((root / "workspaces/records" / system / f"{mid}.json").read_bytes())
        patch_hash = hashlib.sha256(patch.read_bytes()).hexdigest()
        diff = subprocess.check_output(
            ["git", "diff", "--binary", "--no-ext-diff", "--"],
            cwd=workspace,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
        diff_hash = hashlib.sha256(diff.encode()).hexdigest()
        if (
            record["patch_sha256"] != patch_hash
            or record["applied_diff_sha256"] != diff_hash
            or record["baseline_commit"] != pin
            or record["mutation_id"] != mid
            or subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=workspace)
            or subprocess.check_output(
                ["git", "ls-files", "--others", "--exclude-standard"], cwd=workspace
            )
        ):
            raise AstronomyRuntimeError("Unverified Astronomy mutant")
        subprocess.run(
            ["git", "apply", "--reverse", "--check", str(patch)],
            cwd=workspace,
            timeout=30,
            check=True,
        )
    elif subprocess.check_output(["git", "status", "--porcelain"], cwd=workspace):
        raise AstronomyRuntimeError("Dirty Astronomy baseline")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=workspace).decode().strip() != pin:
        raise AstronomyRuntimeError("Wrong Astronomy revision")
    output.mkdir(parents=True, exist_ok=False)
    return RuntimeExecutionRecord(
        system_id=system,
        mutation_id=mid,
        variant=variant,
        baseline_commit=pin,
        workspace=workspace.relative_to(root).as_posix(),
        output_directory=output.relative_to(root).as_posix(),
        otlp_trace_file=(output / "traces.otlp.json").relative_to(root).as_posix(),
        patch_sha256=patch_hash,
        applied_diff_sha256=diff_hash,
    )


def main() -> int:
    args = parse_args()
    if args.capture_dir:
        from execute_jss_phase4 import wait_for_slot

        wait_for_slot(args.capture_dir)

    root = args.project_root.resolve()
    require_fresh_case(root, ASTRONOMY_SYSTEM_ID, args.mutation)

    variant = RuntimeVariant(args.variant)

    profile = require_astronomy_runtime_profile(args.mutation)
    if args.capture_dir:
        record = prepared_capture(root, args.mutation, variant, args.capture_dir)
    else:
        destination = (
            root / "results/runtime/raw" / ASTRONOMY_SYSTEM_ID / args.mutation / variant.value
        )
        if destination.exists() and any(destination.iterdir()):
            raise AstronomyRuntimeError(
                "Existing capture is protected. Use a new attempt directory."
            )
        record, _ = prepare_runtime_execution(
            project_root=root,
            mutation_id=args.mutation,
            variant=variant,
            replace_mutant=args.replace_mutant,
        )
    workspace = (root / record.workspace).resolve()
    output_directory = root / record.output_directory
    raw_trace_file = output_directory / "traces.otlp.jsonl"
    normalized_trace_file = root / record.otlp_trace_file

    collector_config = (
        root / "runtime" / "astronomy" / "otelcol-capture.yml"
    ).resolve()

    compose_override = (
        root / "runtime" / "astronomy" / "compose.runtime.yaml"
    ).resolve()

    environment = dict(os.environ)

    environment["ARCHDRIFT_CAPTURE_DIR"] = output_directory.as_posix()

    environment["ARCHDRIFT_NETWORK_NAME"] = (
        f"archdrift-"
        f"{record.system_id}-"
        f"{args.mutation.lower()}-"
        f"{variant.value}"
    )
    if args.capture_dir:
        # A suspended Docker VM can leave an empty network busy after teardown.
        # Retries must be isolated from any earlier attempt.
        environment["ARCHDRIFT_NETWORK_NAME"] += f"-{output_directory.parent.name}"
    environment["ARCHDRIFT_COLLECTOR_CONFIG"] = collector_config.as_posix()

    # Do not use DEMO_VERSION=latest
    # during the experiment.
    environment["DEMO_VERSION"] = ASTRONOMY_VERSION

    compose = [
        "docker",
        "compose",
        "--project-directory",
        str(workspace),
        "-f",
        str(workspace / "compose.yaml"),
    ]

    if profile.compose_mode is AstronomyComposeMode.FULL:
        compose.extend(
            [
                "-f",
                str(workspace / "compose.full.yaml"),
            ]
        )

    compose.extend(
        [
            "-f",
            str(compose_override),
        ]
    )

    if profile.compose_mode is AstronomyComposeMode.FULL:
        compose.extend(
            [
                "-f",
                str(root / "runtime" / "astronomy" / "compose.runtime.full.yaml"),
            ]
        )

    environment["LOCUST_AUTOSTART"] = "false"
    environment["LOCUST_HEADLESS"] = "false"
    environment["COMPOSE_PROJECT_NAME"] = environment["ARCHDRIFT_NETWORK_NAME"]
    overrides = ["services:", "  checkout:", f"    image: {CHECKOUT_IMAGE}"]
    if args.mutation == "AS-M09":
        template = (workspace / "src/frontend-proxy/envoy.tmpl.yaml").as_posix()
        overrides += [
            "  frontend-proxy:",
            "    ports: !override",
            '      - "127.0.0.1:8080:8080"',
            '      - "127.0.0.1:10000:10000"',
            "    volumes:",
            f'      - "{template}:/home/envoy/envoy.tmpl.yaml:ro"',
        ]
    # Service code changes use isolated tags. Descriptor edits reuse the official images.
    build = variant == RuntimeVariant.MUTANT and args.mutation in {"AS-M07", "AS-M10"}
    if build:
        service = profile.build_services[0]
        overrides += [
            f"  {service}:",
            f"    image: archdrift-phase4-{service}:{args.mutation.lower()}",
        ]
    override = output_directory / "profile.yaml"
    override.write_text("\n".join(overrides) + "\n", encoding="utf-8")
    compose.extend(["-f", str(override)])
    # Cold Ruby startup exceeded the first readiness window. The separate Node probe
    # also timed out at 137/140 MiB even after the payment server started listening.
    # Retain the original commands, ports, retry counts and 600 s command deadline.
    readiness = output_directory / "readiness.yaml"
    cold = [
        "email",
        "astronomy-db",
        "ad",
        "payment",
        "recommendation",
        "product-catalog",
        "checkout",
        "frontend",
    ]
    if profile.compose_mode is AstronomyComposeMode.FULL:
        cold.append("kafka")
    # The Go process and its separate gRPC probe share a 20 MiB cgroup upstream.
    # Give the probes room without changing Go heap targets, sampling or application code.
    memory = {"payment": "256M", "checkout": "128M", "product-catalog": "96M"}
    readiness.write_text(
        "services:\n"
        + "".join(
            f"  {name}:\n    healthcheck:\n      start_period: 240s\n"
            + ("      timeout: 20s\n" if name in memory or name == "frontend" else "")
            + (
                "    deploy:\n      resources:\n        limits:\n"
                f"          memory: {memory[name]}\n"
                if name in memory
                else ""
            )
            for name in cold
        ),
        encoding="utf-8",
    )
    compose.extend(["-f", str(readiness)])

    def inspect(*command: str) -> str:
        return subprocess.check_output(
            command, cwd=workspace, env=environment, text=True, encoding="utf-8", timeout=60
        ).strip()

    if inspect(*compose, "ps", "--all", "--quiet"):
        raise AstronomyRuntimeError("Existing deployment for this profile")
    try:
        if build:
            run_command(
                compose + ["build", *profile.build_services], cwd=workspace, environment=environment
            )

        if profile.compose_mode is AstronomyComposeMode.FULL:
            print("[INFO] Starting Kafka before the " "application dependency graph.")

            kafka_up_result = run_command(
                compose
                + [
                    "up",
                    "-d",
                    "--no-build",
                    "kafka",
                ],
                cwd=workspace,
                environment=environment,
                check=False,
            )

            if kafka_up_result.returncode != 0:
                raise AstronomyRuntimeError("Kafka container failed to start.")

            wait_for_container_health(
                container_name="kafka",
                cwd=workspace,
                environment=environment,
                timeout_seconds=600,
            )

            print("[INFO] Kafka is ready; starting " "Astronomy application services.")

        runtime_services = [
            "frontend",
            *profile.extra_services,
        ]

        up_result = run_command(
            compose
            + [
                "up",
                "-d",
                "--no-build",
                *runtime_services,
            ],
            cwd=workspace,
            environment=environment,
            check=False,
        )

        if up_result.returncode != 0:
            print(
                "[ERROR] Astronomy Shop startup failed. "
                "Collecting diagnostics before cleanup."
            )

            run_command(
                compose
                + [
                    "ps",
                    "-a",
                ],
                cwd=workspace,
                environment=environment,
                check=False,
            )

            diagnostic_services: tuple[str, ...] = (
                "frontend",
                "checkout",
                "payment",
                "product-catalog",
                "shipping",
                "quote",
                "recommendation",
                "cart",
                "email",
            )

            if profile.compose_mode is AstronomyComposeMode.FULL:
                diagnostic_services = (
                    "kafka",
                    *diagnostic_services,
                )

            for diagnostic_service in diagnostic_services:
                run_command(
                    compose
                    + [
                        "logs",
                        "--no-color",
                        "--tail",
                        "120",
                        diagnostic_service,
                    ],
                    cwd=workspace,
                    environment=environment,
                    check=False,
                )

                run_command(
                    [
                        "docker",
                        "inspect",
                        diagnostic_service,
                        "--format",
                        "{{json .State.Health}}",
                    ],
                    cwd=workspace,
                    environment=environment,
                    check=False,
                )

            raise AstronomyRuntimeError("Astronomy Shop failed to start.")

        wait_for_container_health(
            container_name="checkout",
            cwd=workspace,
            environment=environment,
            timeout_seconds=600,
        )

        wait_for_container_health(
            container_name="frontend", cwd=workspace, environment=environment, timeout_seconds=420,
        )
        frontend_url = resolve_frontend_url(
            compose=compose,
            cwd=workspace,
            environment=environment,
        )

        wait_for_frontend(
            frontend_url=frontend_url,
        )

        if profile.workload is AstronomyWorkload.CHECKOUT:
            try:
                run_checkout(
                    frontend_url=frontend_url,
                    mutation_id=args.mutation,
                    variant=variant,
                )

            except AstronomyRuntimeError:
                print(
                    "[ERROR] Astronomy workload failed. "
                    "Collecting runtime diagnostics."
                )

                for diagnostic_service in (
                    "frontend",
                    "checkout",
                    "cart",
                    "product-catalog",
                    "currency",
                    "shipping",
                    "quote",
                    "payment",
                    "email",
                    "kafka",
                ):
                    run_command(
                        compose
                        + [
                            "logs",
                            "--no-color",
                            "--tail",
                            "200",
                            diagnostic_service,
                        ],
                        cwd=workspace,
                        environment=environment,
                        check=False,
                    )

                raise
        else:
            raise AstronomyRuntimeError(
                "Unsupported Astronomy workload: " f"{profile.workload}"
            )

        # Give SDK batch exporters and
        # Collector file exporter time to
        # flush the controlled request.
        time.sleep(5)

        deployed = inspect(*compose, "ps", "--services", "--status", "running").splitlines()
        if not {*runtime_services, "checkout", "otel-collector"} <= set(deployed):
            raise AstronomyRuntimeError(f"Incomplete deployment: {deployed}")
        images = {
            service: inspect("docker", "inspect", "--format", "{{.Image}}", service)
            for service in sorted(deployed)
        }
        if images["checkout"] != inspect(
            "docker", "image", "inspect", "--format", "{{.Id}}", CHECKOUT_IMAGE
        ):
            raise AstronomyRuntimeError("Unexpected checkout image")
        keys = {
            "AD_ADDR",
            "QUOTE_ADDR",
            "QUOTE_PORT",
            "CURRENCY_ADDR",
            "SHIPPING_ADDR",
            "OTEL_TRACES_SAMPLER",
            "OTEL_TRACES_SAMPLER_ARG",
            "OTEL_SERVICE_NAME",
        }
        bindings = {}
        for service in sorted(
            {"frontend", "checkout", "recommendation", "shipping", *profile.extra_services}
        ):
            settings = json.loads(
                inspect("docker", "inspect", "--format", "{{json .Config.Env}}", service)
            )
            bindings[service] = dict(
                v.split("=", 1) for v in settings if v.split("=", 1)[0] in keys
            )
        if args.mutation == "AS-M09":
            routes = inspect("docker", "exec", "frontend-proxy", "cat", "/home/envoy/envoy.yaml")
            (output_directory / "routes.yaml").write_text(routes, encoding="utf-8")
            if ('prefix: "/quotes/"' in routes) != (variant == RuntimeVariant.MUTANT):
                raise AstronomyRuntimeError("Proxy route deployment mismatch")
        if args.mutation == "AS-M10":
            # Capture a diagnostic even if no receipt is delivered.
            try:
                stats = subprocess.run(
                    ["docker", "exec", "kafka", "/opt/kafka/bin/kafka-get-offsets.sh",
                     "--bootstrap-server", "kafka:9092", "--topic", "accounting-receipts"],
                    capture_output=True, timeout=90, check=False,
                )
                diagnostic = stats.stdout + stats.stderr
            except subprocess.TimeoutExpired as exc:
                diagnostic = b"Offset query timed out after 90 seconds.\n" + (exc.stdout or b"")
            (output_directory / "offsets.txt").write_bytes(diagnostic)
    finally:
        run_command(
            compose
            + [
                "down",
                "--volumes",
                "--remove-orphans",
            ],
            cwd=workspace,
            environment=environment,
            check=False,
        )

    record_count = merge_otlp_json_lines(
        source=raw_trace_file,
        destination=(normalized_trace_file),
    )

    digest = validate_capture(normalized_trace_file, "checkout")
    execution = {
        **record.model_dump(mode="json"),
        "trace_sha256": digest,
        "raw_trace_sha256": hashlib.sha256(raw_trace_file.read_bytes()).hexdigest(),
        "workload": {"scenario": profile.workload.value, "passed": True},
        "execution_valid": True,
        "records": record_count,
        "images": images,
        "bindings": bindings,
        "compose": profile.compose_mode.value,
        "collector_sha256": hashlib.sha256(collector_config.read_bytes()).hexdigest(),
    }
    with (output_directory / "execution.json").open("x", encoding="utf-8") as file:
        json.dump(execution, file, indent=2, sort_keys=True)
    write_detector_outcome(root, normalized_trace_file, ASTRONOMY_SYSTEM_ID, args.mutation)
    print(f"[OK] {args.mutation} {variant.value} checkout and capture completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
