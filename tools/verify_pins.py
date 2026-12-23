"""Independently reproduce the archive bytes in disposable directories."""

import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from iedc.manifest import artifacts, blob, load, require, sha


def verify(root: Path, subjects: Path, path: Path) -> None:
    data = load(path)
    seen = set()
    for q in data["assessments"]:
        record = q["acquisition_path"]
        if record in seen:
            continue
        system = q["subject_system"]
        name = data["profiles"][system]["original_path"]
        original = blob(subjects / system, q["revision"], name)
        files, errors = artifacts(q, root, subjects)
        require(not errors, str(errors))
        for member in q["companion_artifact_paths"]:
            require(
                files[member] == blob(subjects / system, q["revision"], Path(member).name), member
            )
        with TemporaryDirectory() as folder:
            target = Path(folder) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(original)
            if q["patch_path"]:
                patch = (root / q["patch_path"]).read_bytes()
                require(sha(patch) == q["patch_sha256"], "Patch mismatch " + record)
                if b"+++ b/" + name.encode() in patch:
                    subprocess.run(
                        ["git", "apply", "--whitespace=nowarn", "--include=" + name, "-"],
                        cwd=folder,
                        input=patch.replace(b"\r\n", b"\n"),
                        check=True,
                    )
            recovered = target.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            require(recovered == files[q["descriptor_path"]], "Postimage mismatch " + record)
        seen.add(record)
    print(f"Verified {len(seen)} role acquisitions against pinned Git objects and patches")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--subjects", type=Path)
    cli.add_argument("--manifest", type=Path, default=Path("experiments/query-manifest.json"))
    args = cli.parse_args()
    verify(args.archive, args.subjects or args.archive / "subjects", args.manifest)
