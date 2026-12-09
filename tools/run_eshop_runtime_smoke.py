from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path


SYSTEM_ID = "eshop"
MUTATION_ID = "ES-M01"
VARIANT = "baseline"

USERNAME = "alice"
PASSWORD = "Pass123$"


class EShopRuntimeSmokeError(RuntimeError):
    pass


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

    return parser.parse_args()


def run_command(
    command: list[str],
    *,
    cwd: Path,
    environment: Mapping[str, str],
    check: bool = True,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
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
) -> None:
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

    print(
        "[OK] "
        f"{executable}: "
        f"{result.stdout.strip()}"
    )


def wait_for_resource(
    *,
    resource: str,
    apphost: Path,
    workspace: Path,
    environment: Mapping[str, str],
    timeout_seconds: int = 300,
) -> None:
    run_command(
        [
            "aspire",
            "wait",
            resource,
            "--status",
            "healthy",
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
        document = json.loads(content)

    except json.JSONDecodeError as exc:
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


def main() -> int:
    args = parse_args()

    root = args.project_root.resolve()

    workspace = (
        root
        / "subjects"
        / SYSTEM_ID
    ).resolve()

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

    output_directory = (
        root
        / "results"
        / "runtime"
        / "smoke"
        / SYSTEM_ID
        / MUTATION_ID
        / VARIANT
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_files = (
        output_directory
        / "aspire-start.json",
        output_directory
        / "aspire-resources.json",
        output_directory
        / "aspire-traces.json",
        output_directory
        / "aspire-spans.json",
        output_directory
        / "basket-api-logs.json",
    )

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

    environment = dict(
        os.environ
    )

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

    require_executable(
        "aspire",
        cwd=workspace,
        environment=environment,
    )

    require_executable(
        "dotnet",
        cwd=workspace,
        environment=environment,
    )

    require_executable(
        "node",
        cwd=workspace,
        environment=environment,
    )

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
        for resource in (
            "identity-api",
            "catalog-api",
            "basket-api",
            "webapp",
        ):
            wait_for_resource(
                resource=resource,
                apphost=apphost,
                workspace=workspace,
                environment=environment,
                timeout_seconds=300,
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
            "[INFO] Running authenticated "
            "eShop Cart journey."
        )

        # The project's existing setup project performs the real
        # Alice Authorization Code login. CartTest subsequently
        # causes WebApp -> BasketService.GetBasket traffic.
        run_command(
            [
                "npx",
                "playwright",
                "test",
                "e2e/CartTest.spec.ts",
                "--project",
                "e2e tests logged in",
                "--workers",
                "1",
            ],
            cwd=workspace,
            environment=environment,
        )

        print(
            "[OK] authenticated Cart workload completed"
        )

        # Aspire uses short OTLP batch intervals, but keep a small
        # deterministic flush window before querying the dashboard.
        time.sleep(5)

        capture_json(
            command=[
                "aspire",
                "otel",
                "traces",
                "basket-api",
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
                "basket-api",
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

    print()
    print(
        "[OK] ES-M01/baseline runtime smoke completed."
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