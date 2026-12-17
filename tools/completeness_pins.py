"""Optional local Git cross-check of the acquisition declaration inputs. No builds or services."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import Row
from archdrift.experiments.subjects import load_subject_lock

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = Path("evidence/study/completeness-v1")
DESIGN = Path("cases/study/completeness-v1")
REPORT = Path("results/study/completeness-v1")
PRIOR = Path("results/study/evaluation-v1")


def recover() -> dict[str, bytes]:
    """Recover only the hash-bound descriptor, including source-only unchanged variants."""
    files = {}
    origins: Row = {}
    pins = load_subject_lock(ROOT / "cases/subjects.lock.yaml")
    (ROOT / "workspaces").mkdir(exist_ok=True)
    for subject in pins.subjects:
        sid = subject.id

        def blob(name: str, system: str = sid, commit: str = subject.commit) -> bytes:
            return subprocess.check_output(
                ["git", "-C", str(ROOT / "subjects" / system), "show", commit + ":" + name]
            )

        files[sid + "/LICENSE"] = blob("LICENSE")
        if sid == "astronomy-shop":
            files[sid + "/compose.full.yaml"] = blob("compose.full.yaml")
            env = blob(".env")
            selected = [
                s
                for s in env.decode().splitlines()
                if re.match(r"^(?:[A-Z_]+_ADDR|FRONTEND_HOST|[A-Z_]+_PORT)=", s)
            ]
            files[sid + "/address-defaults.json"] = (
                json.dumps(
                    {"upstream_env_sha256": hashlib.sha256(env).hexdigest(), "lines": selected},
                    indent=2,
                )
                + "\n"
            ).encode()
        for path in sorted(
            ROOT.glob(f"evidence/study/acquisition-v*/{sid}/non-runtime/*/acquisition.json")
        ):
            meta = json.loads(path.read_bytes())
            name = meta["descriptor"]
            variant = meta["variant"]
            if variant == "benign":
                continue
            if meta["commit"] != subject.commit or path.parent.name != variant:
                raise ValueError(path)
            original = blob(name)
            data = original
            if variant != "baseline":
                patch = ROOT / "mutations/patches" / sid / (variant + ".patch")
                if sha(patch) != meta["patch_sha256"]:
                    raise ValueError(patch)
                if f"diff --git a/{name} " in patch.read_text(encoding="utf-8"):
                    with tempfile.TemporaryDirectory(dir=ROOT / "workspaces") as folder:
                        target = Path(folder) / name
                        target.parent.mkdir(exist_ok=True, parents=True)
                        target.write_bytes(original)
                        subprocess.run(
                            ["git", "apply", "--no-index", "--include=" + name, str(patch)],
                            cwd=folder,
                            check=True,
                            env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(folder).parent)),
                        )
                        data = target.read_bytes()
            key = f"{sid}/{'baseline' if original == data else variant}/{Path(name).name}"
            captured = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if hashlib.sha256(captured).hexdigest() != meta["descriptor_sha256"]:
                raise ValueError(f"Acquisition mismatch {key}")
            files[key] = captured
            origins[path.relative_to(ROOT).as_posix()] = key
    files["bindings.json"] = (json.dumps(origins, sort_keys=True, indent=2) + "\n").encode()
    return files


if __name__ == "__main__":
    recovered = recover()
    for name, raw in recovered.items():
        if (ROOT / EVIDENCE / name).read_bytes() != raw:
            raise ValueError(name)
    print("Verified local pinned files", len(recovered))
