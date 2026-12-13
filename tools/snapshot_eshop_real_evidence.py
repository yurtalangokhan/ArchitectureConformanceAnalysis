from __future__ import annotations

import argparse
import json
from pathlib import Path

from archdrift.experiments.evidence_snapshot import (
    write_observation_snapshot,
)
from archdrift.experiments.mutant_workspace import (
    MutationWorkspaceManager,
)
from archdrift.experiments.non_runtime import (
    NonRuntimeEvidenceRunner,
)
from archdrift.experiments.static_profile import (
    load_non_runtime_evidence_profile,
)
from archdrift.experiments.subjects import (
    load_subject_lock,
)
from archdrift.model.mutation import (
    load_mutation_oracle,
)
from archdrift.model.mutation_implementation import (
    load_mutation_implementation_manifest,
)

MUTATION_PREFIXES = {"eshop": "ES", "teastore": "TS"}


EXPECTED_NON_RUNTIME = (False, True, True, False, False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare eShop mutation workspaces and freeze "
            "real non-runtime evidence."
        ),
    )
    parser.add_argument("--subject", choices=MUTATION_PREFIXES, default="eshop")

    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
    )

    parser.add_argument(
        "--replace-workspaces",
        action="store_true",
        help=(
            "Recreate existing eShop mutant workspaces "
            "from the exact locked baseline."
        ),
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "Replace an existing frozen non-runtime "
            "evidence snapshot."
        ),
    )

    return parser.parse_args()


def ensure_workspace(
    *,
    root: Path,
    manager: MutationWorkspaceManager,
    system_id: str,
    mutation_id: str,
    replace: bool,
) -> Path:
    workspace = (
        root
        / "workspaces"
        / "mutants"
        / system_id
        / mutation_id
    )

    if workspace.exists() and not replace:
        if not workspace.is_dir():
            raise RuntimeError(
                "Mutation workspace path exists "
                "but is not a directory: "
                f"{workspace}"
            )

        print(
            "[REUSE] "
            f"{mutation_id}: "
            f"{workspace}"
        )

        return workspace.resolve()

    record = manager.prepare(
        mutation_id=mutation_id,
        replace=workspace.exists(),
    )
    record_path = root / "workspaces" / "records" / system_id / f"{mutation_id}.json"
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(
        json.dumps(record.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8"
    )

    prepared = Path(
        record.workspace
    ).resolve()

    print(
        "[OK] "
        f"{mutation_id} workspace prepared: "
        f"{prepared}"
    )

    return prepared


def main() -> int:
    args = parse_args()

    root = args.project_root.resolve()
    system_id = args.subject

    subject_lock = load_subject_lock(
        root
        / "cases"
        / "subjects.lock.yaml"
    )

    implementation_manifest = (
        load_mutation_implementation_manifest(
            root
            / "mutations"
            / "implementation-manifest.yaml"
        )
    )

    manager = MutationWorkspaceManager(
        project_root=root,
        subject_lock=subject_lock,
        implementation_manifest=(
            implementation_manifest
        ),
    )

    base_profile = (
        load_non_runtime_evidence_profile(
            root
            / "cases"
            / "real-evidence.yaml",
            subject_id=system_id,
        )
    )

    runner = NonRuntimeEvidenceRunner()

    for index, expected in enumerate(EXPECTED_NON_RUNTIME, start=1):
        mutation_id = f"{MUTATION_PREFIXES[system_id]}-M{index:02}"
        workspace = ensure_workspace(
            root=root,
            manager=manager,
            system_id=system_id,
            mutation_id=mutation_id,
            replace=args.replace_workspaces,
        )

        output_root = (
            root
            / "evidence"
            / "real"
            / "experiments"
            / system_id
            / mutation_id
            / "non-runtime"
        )

        snapshot_file = (
            output_root
            / "observations.json"
        )

        if (
            snapshot_file.is_file()
            and not args.force
        ):
            print(
                "[SKIP] "
                f"{mutation_id}: "
                "snapshot already exists"
            )
            continue

        relative_workspace = (
            workspace
            .relative_to(root)
            .as_posix()
        )

        profile = (
            base_profile.model_copy(
                update={
                    "subject_root": (
                        relative_workspace
                    )
                }
            )
        )

        print()
        print(
            "=" * 72
        )
        print(
            "[RUN] "
            f"{mutation_id} "
            "real non-runtime evidence"
        )
        print(
            "=" * 72
        )

        result = runner.run(
            project_root=root,
            profile=profile,
            rule_pack_root=(
                root
                / "rules"
                / "semgrep"
                / "packs"
            ),
            output_root=output_root,
        )

        observations = (
            *result.deployment_observations,
            *result.source_static_observations,
        )

        oracle = load_mutation_oracle(
            root
            / "mutations"
            / system_id
            / f"{mutation_id}.yaml"
        )

        expected_relations = (
            oracle
            .expected_delta
            .added_relation_identities
        )

        observed_relations = (
            result
            .views
            .combined
            .reconstruction
            .graph
            .relation_identities
        )

        detected = bool(
            expected_relations
            & observed_relations
        )


        deployment_count = len(
            result
            .views
            .deployment
            .reconstruction
            .graph
            .relation_identities
        )

        static_count = len(
            result
            .views
            .source_static
            .reconstruction
            .graph
            .relation_identities
        )

        combined_count = len(
            result
            .views
            .combined
            .reconstruction
            .graph
            .relation_identities
        )

        print(
            "[RESULT] "
            f"{mutation_id}: "
            f"non_runtime_detected={detected}; "
            f"expected={expected}; "
            f"deployment_relations={deployment_count}; "
            f"static_relations={static_count}; "
            f"combined_relations={combined_count}"
        )

        if detected is not expected:
            raise RuntimeError(
                f"{system_id} non-runtime acceptance "
                "criterion failed: "
                f"{mutation_id}; "
                f"expected={expected}; "
                f"observed={detected}"
            )

        write_observation_snapshot(
            path=snapshot_file, system_id=system_id,
            variant=mutation_id, observations=observations,
        )

        print(
            "[OK] "
            f"{mutation_id} "
            "non-runtime evidence frozen"
        )

    print()
    print(
        f"[OK] {system_id} real non-runtime "
        "evidence acquisition completed."
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
