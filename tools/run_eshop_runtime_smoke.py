from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from convert_aspire_spans import convert_spans

from archdrift.experiments.mutant_workspace import MutationWorkspaceRecord
from archdrift.experiments.otlp_capture import relation_present
from archdrift.model.graph import NodeType, RelationType
from archdrift.model.mutation import load_mutation_oracle

SYSTEM_ID = "eshop"
RUNTIME_DETECTION = {
    "ES-M01": True, "ES-M02": False, "ES-M03": True, "ES-M04": False, "ES-M05": True,
}
BASELINE_COMMIT = "b4a40872005d4bb29e5b1fa1ff7e244143d39215"
ARTIFACT_NAMES = (
    "aspire-start.json",
    "aspire-resources.json",
    "aspire-traces.json",
    "aspire-spans.json",
    "basket-api-logs.json",
    "traces.otlp.json",
)

USERNAME = "alice"
PASSWORD = "Pass123$"


class EShopRuntimeSmokeError(RuntimeError):
    pass


def sanitize_diagnostics(content: str, filename: str) -> object:
    if filename in {"aspire-resources.json", "basket-api-logs.json"}:
        content = re.sub(r"(?i)(password=)[^;,\"\s]+", r"\1[redacted]", content)
        content = re.sub(r"(://[^/\"\s:@]+:)[^/@\"\s]+@", r"\1[redacted]@", content)
    document = json.loads(content)
    if filename == "aspire-resources.json":
        for resource in document["resources"]:
            resource.pop("environment", None)
    return document


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the first deterministic eShop runtime smoke "
            "experiment for ES-M01 baseline."
        ),
    )

    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
    )

    parser.add_argument(
        "--force-output",
        action="store_true",
    )
    parser.add_argument("--variant", choices=("baseline", "mutant"), default="baseline")
    parser.add_argument("--mutation", choices=RUNTIME_DETECTION, default="ES-M01")
    parser.add_argument("--no-build", action="store_true")

    return parser.parse_args()


def run_command(
    command: list[str],
    *,
    cwd: Path,
    environment: Mapping[str, str],
    check: bool = True,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    if command[0] == "aspire":
        executable = shutil.which("aspire", path=environment.get("PATH"))
        if executable is None:
            raise EShopRuntimeSmokeError("Aspire CLI is missing from PATH.")
        command = [executable, *command[1:]]

    print(
        "$",
        " ".join(command),
    )

    result = subprocess.run(
        command,
        cwd=cwd,
        env=dict(environment),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture_output,
        check=False,
    )

    if check and result.returncode != 0:
        stderr = (
            result.stderr.strip()
            if result.stderr
            else ""
        )

        stdout = (
            result.stdout.strip()
            if result.stdout
            else ""
        )

        message = stderr or stdout

        raise EShopRuntimeSmokeError(
            "Command failed:\n"
            f"{' '.join(command)}\n"
            f"{message}"
        )

    return result


def require_executable(
    executable: str,
    *,
    cwd: Path,
    environment: Mapping[str, str],
) -> str:
    result = run_command(
        [
            executable,
            "--version",
        ],
        cwd=cwd,
        environment=environment,
        check=False,
        capture_output=True,
    )

    if result.returncode != 0:
        raise EShopRuntimeSmokeError(
            f"Required executable is unavailable: {executable}"
        )

    version = result.stdout.strip()
    print(
        "[OK] "
        f"{executable}: {version}"
    )
    return version


def wait_for_resource(
    *,
    resource: str,
    apphost: Path,
    workspace: Path,
    environment: Mapping[str, str],
    status: str = "healthy",
    timeout_seconds: int = 300,
) -> None:
    run_command(
        [
            "aspire",
            "wait",
            resource,
            "--status",
            status,
            "--timeout",
            str(timeout_seconds),
            "--apphost",
            str(apphost),
            "--non-interactive",
        ],
        cwd=workspace,
        environment=environment,
    )

    print(
        "[OK] "
        f"{resource} ready"
    )


def capture_json(
    *,
    command: list[str],
    destination: Path,
    cwd: Path,
    environment: Mapping[str, str],
) -> None:
    result = run_command(
        command,
        cwd=cwd,
        environment=environment,
        capture_output=True,
    )

    content = result.stdout.strip()

    if not content:
        raise EShopRuntimeSmokeError(
            "Telemetry command returned empty output: "
            + " ".join(command)
        )

    try:
        document = sanitize_diagnostics(content, destination.name)

    except json.JSONDecodeError as exc:
        if destination.name in {"aspire-resources.json", "basket-api-logs.json"}:
            raise EShopRuntimeSmokeError(
                f"Aspire returned invalid JSON for {destination.name}."
            ) from exc
        destination.with_suffix(
            ".raw.txt"
        ).write_text(
            content + "\n",
            encoding="utf-8",
        )

        raise EShopRuntimeSmokeError(
            "Aspire returned non-JSON telemetry output. "
            f"Raw output saved beside {destination}."
        ) from exc

    destination.write_text(
        json.dumps(
            document,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        "[OK] captured: "
        f"{destination}"
    )


def verify_workspace(root: Path, workspace: Path, *, variant: str, mutation: str) -> None:
    def git(*args: str) -> str:
        return run_command(
            ["git", *args], cwd=workspace, environment=os.environ, capture_output=True
        ).stdout

    if git("rev-parse", "HEAD").strip() != BASELINE_COMMIT:
        raise EShopRuntimeSmokeError("eShop checkout does not match the locked commit.")
    if variant == "baseline":
        if git("status", "--porcelain", "--untracked-files=all").strip():
            raise EShopRuntimeSmokeError("Smoke requires a clean eShop baseline.")
        return

    record_path = root / "workspaces" / "records" / SYSTEM_ID / f"{mutation}.json"
    record = MutationWorkspaceRecord.model_validate_json(record_path.read_bytes())
    patch = root / "mutations" / "patches" / SYSTEM_ID / f"{mutation}.patch"
    diff = git("diff", "--binary", "--no-ext-diff", "--")
    untracked = set(git("ls-files", "--others", "--exclude-standard").splitlines())
    added = {
        line.removeprefix("+++ b/")
        for block in patch.read_text(encoding="utf-8").split("diff --git ")
        if "\n--- /dev/null\n" in block
        for line in block.splitlines()
        if line.startswith("+++ b/")
    }
    if (
        (record.system_id, record.mutation_id) != (SYSTEM_ID, mutation)
        or record.baseline_commit != BASELINE_COMMIT
        or Path(record.workspace).resolve() != workspace.resolve()
        or (root / record.patch).resolve() != patch
        or hashlib.sha256(patch.read_bytes()).hexdigest() != record.patch_sha256
        or hashlib.sha256(diff.encode("utf-8")).hexdigest() != record.applied_diff_sha256
        or git("diff", "--cached", "--name-only").strip()
        or untracked != added
    ):
        raise EShopRuntimeSmokeError("eShop mutant does not match its preparation record.")
    git("apply", "--reverse", "--check", str(patch))


def check_runtime(root: Path, path: Path, *, mutation: str, variant: str) -> None:
    oracle = load_mutation_oracle(root / "mutations" / SYSTEM_ID / f"{mutation}.yaml")
    (target_relation,) = oracle.expected_delta.added_relation_identities
    expected = variant == "mutant" and RUNTIME_DETECTION[mutation]
    for (source, relation, target), present in (
        (("webapp", RelationType.CALLS, "basket-api"), True),
        (target_relation, expected),
    ):
        target_type = (
            NodeType.BROKER if relation is RelationType.SUBSCRIBES_TO else NodeType.SERVICE
        )
        actual = relation_present(
            trace_file=path, node_types={source: NodeType.SERVICE, target: target_type},
            source=source, relation=relation, target=target,
        )
        if actual != present:
            raise EShopRuntimeSmokeError(
                f"{source} {relation} {target}: expected {present}, observed {actual}."
            )
        print(f"[OK] {source} {relation} {target} = {actual}")


def write_execution_record(
    root: Path, output: Path, *, variant: str, mutation: str,
    scenario: str, versions: Mapping[str, str],
    reused_from: str | None = None,
) -> None:
    patch = root / "mutations" / "patches" / SYSTEM_ID / f"{mutation}.patch"
    record = {
        "system_id": SYSTEM_ID,
        "mutation_id": mutation,
        "variant": variant,
        "baseline_commit": BASELINE_COMMIT,
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "versions": dict(versions),
        "workload": {"login": "alice", "scenario": scenario, "passed": True},
        "runtime_relation_detected": variant == "mutant" and RUNTIME_DETECTION[mutation],
        "reused_from": reused_from,
        "artifacts_sha256": {
            name: hashlib.sha256((output / name).read_bytes()).hexdigest()
            for name in ARTIFACT_NAMES
        },
    }
    with (output / "execution.json").open("x", encoding="utf-8") as file:
        json.dump(record, file, indent=2)
        file.write("\n")


def main() -> int:
    args = parse_args()

    root = args.project_root.resolve()

    mutation = args.mutation
    scenario = "CartTest.spec.ts" if mutation in {"ES-M01", "ES-M02"} else "CheckoutTest.spec.ts"
    telemetry_filter = ["basket-api"] if mutation == "ES-M01" else []
    output_root = root / "results" / "runtime" / "smoke" / SYSTEM_ID / mutation
    workspace = root / "subjects" / SYSTEM_ID
    if args.variant == "mutant":
        check_runtime(
            root, output_root / "baseline" / "traces.otlp.json",
            mutation=mutation, variant="baseline",
        )
        workspace = root / "workspaces" / "mutants" / SYSTEM_ID / mutation

    if not workspace.is_dir():
        raise EShopRuntimeSmokeError(
            "Locked eShop subject checkout is missing: "
            f"{workspace}"
        )

    apphost = (
        workspace
        / "src"
        / "eShop.AppHost"
        / "eShop.AppHost.csproj"
    )

    if not apphost.is_file():
        raise EShopRuntimeSmokeError(
            "eShop AppHost project not found: "
            f"{apphost}"
        )

    verify_workspace(root, workspace, variant=args.variant, mutation=mutation)

    output_directory = output_root / args.variant

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )
    record_file = output_directory / "execution.json"
    if record_file.is_file():
        record = json.loads(record_file.read_bytes())
        if record["baseline_commit"] != BASELINE_COMMIT or record["variant"] != args.variant:
            raise EShopRuntimeSmokeError("Existing smoke record has mismatched provenance.")
        for name in ARTIFACT_NAMES:
            digest = hashlib.sha256((output_directory / name).read_bytes()).hexdigest()
            if digest != record["artifacts_sha256"].get(name):
                raise EShopRuntimeSmokeError(f"Existing smoke artifact hash mismatch: {name}")
        check_runtime(
            root, output_directory / "traces.otlp.json", mutation=mutation, variant=args.variant,
        )
        print(f"[OK] Reusing completed {mutation}/{args.variant} smoke at {output_directory}")
        return 0

    output_files = tuple(output_directory / name for name in ARTIFACT_NAMES)

    existing = tuple(
        path
        for path in output_files
        if path.exists()
    )

    if existing and not args.force_output:
        names = ", ".join(
            path.name
            for path in existing
        )

        raise EShopRuntimeSmokeError(
            "Smoke artifacts already exist: "
            f"{names}. "
            "Use --force-output only when intentionally "
            "replacing this smoke run."
        )

    if args.force_output:
        for path in output_files:
            path.unlink(
                missing_ok=True,
            )

    if args.variant == "baseline" and mutation in {"ES-M04", "ES-M05"}:
        shared = output_root.parent / "ES-M03" / "baseline"
        shared_record = shared / "execution.json"
        if shared_record.is_file():
            record = json.loads(shared_record.read_bytes())
            check_runtime(root, shared / "traces.otlp.json", mutation=mutation, variant="baseline")
            for name in ARTIFACT_NAMES:
                content = (shared / name).read_bytes()
                if hashlib.sha256(content).hexdigest() != record["artifacts_sha256"].get(name):
                    raise EShopRuntimeSmokeError(f"Shared baseline artifact hash mismatch: {name}")
                with (output_directory / name).open("xb") as file:
                    file.write(content)
            write_execution_record(
                root, output_directory, variant="baseline", mutation=mutation,
                scenario=scenario, versions=record["versions"],
                reused_from=shared.relative_to(root).as_posix(),
            )
            print(f"[OK] Reusing shared checkout baseline for {mutation}")
            return 0

    environment = dict(
        os.environ
    )
    # Catalog.API otherwise regenerates tracked OpenAPI documents during build.
    environment["OpenApiGenerateDocuments"] = "false"
    environment.pop("ARCHDRIFT_ES_M04_TRIGGER", None)

    # Force the eShop AppHost to select HTTP launch profiles.
    # This keeps WebApp on the deterministic localhost:5045
    # endpoint already used by the project's Playwright suite.
    environment[
        "ESHOP_USE_HTTP_ENDPOINTS"
    ] = "1"

    environment[
        "USERNAME1"
    ] = USERNAME

    environment[
        "PASSWORD"
    ] = PASSWORD

    # playwright.config.ts starts an AppHost itself when CI=true.
    # We already own the AppHost lifecycle here.
    environment.pop(
        "CI",
        None,
    )

    versions = {
        executable: require_executable(executable, cwd=workspace, environment=environment)
        for executable in ("aspire", "dotnet", "node")
    }

    playwright_package = (
        workspace
        / "node_modules"
        / "@playwright"
        / "test"
    )

    if not playwright_package.exists():
        raise EShopRuntimeSmokeError(
            "Playwright dependencies are not installed. "
            "Run 'npm ci' in subjects/eshop first."
        )
    versions["playwright"] = run_command(
        ["node", str(playwright_package / "cli.js"), "--version"],
        cwd=workspace, environment=environment, capture_output=True,
    ).stdout.strip()

    # Never interactively select another AppHost.
    # Stop only this exact eShop AppHost if a previous execution
    # was left running.
    run_command(
        [
            "aspire",
            "stop",
            "--apphost",
            str(apphost),
            "--non-interactive",
        ],
        cwd=workspace,
        environment=environment,
        check=False,
    )

    try:
        start = run_command(
            [
                "aspire",
                "start",
                *(["--no-build"] if args.no_build else []),
                "--apphost",
                str(apphost),
                "--format",
                "Json",
                "--non-interactive",
            ],
            cwd=workspace,
            environment=environment,
            capture_output=True,
        )

        if not start.stdout.strip():
            raise EShopRuntimeSmokeError(
                "aspire start returned empty JSON output."
            )

        try:
            start_document = json.loads(
                start.stdout
            )

        except json.JSONDecodeError as exc:
            raise EShopRuntimeSmokeError(
                "aspire start did not return valid JSON."
            ) from exc

        if not isinstance(start_document, dict):
            raise EShopRuntimeSmokeError("Aspire start JSON must be an object.")

        dashboard_url = start_document.get("dashboardUrl")
        if isinstance(dashboard_url, str):
            start_document["dashboardUrl"] = urlsplit(dashboard_url)._replace(
                query="", fragment=""
            ).geturl()

        (
            output_directory
            / "aspire-start.json"
        ).write_text(
            json.dumps(
                start_document,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        print(
            "[OK] eShop AppHost started"
        )

        # Only resources needed by the ES-M01 path.
        for resource, status in (
            ("postgres", "healthy"),
            ("identity-api", "healthy"),
            ("redis", "healthy"),
            ("catalog-api", "up"),
            ("basket-api", "up"),
            ("webapp", "up"),
        ):
            try:
                wait_for_resource(
                    resource=resource, status=status, apphost=apphost,
                    workspace=workspace, environment=environment,
                )
            except EShopRuntimeSmokeError:
                if resource != "identity-api":
                    raise
                # Identity's EF migrations can race Aspire's database provisioning.
                run_command(
                    ["aspire", "resource", resource, "start",
                     "--apphost", str(apphost), "--non-interactive"],
                    cwd=workspace,
                    environment=environment,
                )
                wait_for_resource(
                    resource=resource, status=status, apphost=apphost,
                    workspace=workspace, environment=environment,
                )

        capture_json(
            command=[
                "aspire",
                "describe",
                "--apphost",
                str(apphost),
                "--format",
                "Json",
                "--non-interactive",
            ],
            destination=(
                output_directory
                / "aspire-resources.json"
            ),
            cwd=workspace,
            environment=environment,
        )

        print()
        print(
            f"[INFO] Running authenticated eShop {scenario}."
        )

        # The project's existing setup project performs the real
        # Alice Authorization Code login. CartTest subsequently
        # causes WebApp -> BasketService.GetBasket traffic.
        deadline = time.monotonic() + 120
        while True:
            try:
                with urlopen("http://localhost:5045/user/login?returnUrl=/", timeout=15):
                    break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise EShopRuntimeSmokeError("eShop WebApp did not answer HTTP.") from exc
                time.sleep(2)

        run_command(
            [
                "node",
                str(playwright_package / "cli.js"),
                "test",
                f"e2e/{scenario}",
                "--project",
                "e2e tests logged in",
                "--workers",
                "1",
                "--reporter",
                "list",
                "--timeout",
                "90000",
                "--retries",
                "1",
            ],
            cwd=workspace,
            environment=environment,
        )

        print(
            f"[OK] authenticated {scenario} workload completed"
        )

        # Aspire uses short OTLP batch intervals, but keep a small
        # deterministic flush window before querying the dashboard.
        time.sleep(5 if mutation in {"ES-M01", "ES-M02"} else 30)

        capture_json(
            command=[
                "aspire",
                "otel",
                "traces",
                *telemetry_filter,
                "--apphost",
                str(apphost),
                "--limit",
                "200",
                "--format",
                "Json",
                "--non-interactive",
            ],
            destination=(
                output_directory
                / "aspire-traces.json"
            ),
            cwd=workspace,
            environment=environment,
        )

        capture_json(
            command=[
                "aspire",
                "otel",
                "spans",
                *telemetry_filter,
                "--apphost",
                str(apphost),
                "--limit",
                "1000",
                "--format",
                "Json",
                "--non-interactive",
            ],
            destination=(
                output_directory
                / "aspire-spans.json"
            ),
            cwd=workspace,
            environment=environment,
        )

        capture_json(
            command=[
                "aspire",
                "otel",
                "logs",
                "basket-api",
                "--apphost",
                str(apphost),
                "--limit",
                "300",
                "--format",
                "Json",
                "--non-interactive",
            ],
            destination=(
                output_directory
                / "basket-api-logs.json"
            ),
            cwd=workspace,
            environment=environment,
        )

    finally:
        stopped = run_command(
            [
                "aspire",
                "stop",
                "--apphost",
                str(apphost),
                "--non-interactive",
            ],
            cwd=workspace,
            environment=environment,
            check=False,
        )
        resources_path = output_directory / "aspire-resources.json"
        if stopped.returncode == 0 and resources_path.is_file():
            resources = json.loads(resources_path.read_bytes())["resources"]
            persistent = [
                item["name"] for item in resources
                if item["resourceType"] == "Container"
                and item["displayName"] in {"postgres", "eventbus"}
                and re.fullmatch(r"(postgres|eventbus)-[0-9a-f]{8}", item["name"])
            ]
            if persistent:
                run_command(
                    ["docker", "container", "stop", *persistent],
                    cwd=workspace, environment=environment,
                )

    trace_path = output_directory / "traces.otlp.json"
    convert_spans(
        output_directory / "aspire-spans.json", trace_path,
        resources=output_directory / "aspire-resources.json",
    )
    check_runtime(root, trace_path, mutation=mutation, variant=args.variant)
    write_execution_record(
        root, output_directory, variant=args.variant, mutation=mutation,
        scenario=scenario, versions=versions,
    )

    print()
    print(
        f"[OK] {mutation}/{args.variant} runtime execution completed."
    )

    print(
        "[RESULT] "
        f"{output_directory}"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
