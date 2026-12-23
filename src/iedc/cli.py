import argparse
import json
from pathlib import Path

from .execution import population, run, verified
from .manifest import artifacts, load, prepare, require, sha


def main() -> None:
    cli = argparse.ArgumentParser(description="Offline bounded descriptor checks")
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("prepare", "validate", "run", "verify", "compare"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--manifest", type=Path, default=Path("experiments/query-manifest.json"))
        if name in ("prepare", "validate", "run", "compare"):
            cmd.add_argument("--archive", type=Path, default=Path("../ArchitectureDrift"))
        if name in ("validate", "run"):
            cmd.add_argument("--subjects", type=Path)
        if name in ("run", "verify", "compare"):
            cmd.add_argument("--out", type=Path, default=Path("results/study-v1"))
        if name == "prepare":
            cmd.add_argument("--profiles", type=Path, default=Path("experiments/profiles"))
        if name == "compare":
            cmd.add_argument("--ecac", type=Path, required=True)
    args = cli.parse_args()
    try:
        if args.command == "prepare":
            result = population(prepare(args.archive, args.profiles, args.manifest))
        elif args.command in ("verify", "compare"):
            rows = verified(args.manifest, args.out)
            if args.command == "compare":
                from .comparison import compare

                result = compare(args.manifest, args.out, args.archive, args.ecac, rows)
            else:
                result = {"verified_assessments": len(rows)}
        else:
            subjects = args.subjects or args.archive / "subjects"
            if args.command == "validate":
                data = load(args.manifest)
                issues: list[str] = []
                for q in data["assessments"]:
                    _, errors = artifacts(q, args.archive, subjects)
                    issues.extend(q["assessment_id"] + " " + e for e in errors)
                    for key in ("contract", "patch"):
                        if q[key + "_path"]:
                            path = args.archive / q[key + "_path"]
                            if not path.is_file() or sha(path.read_bytes()) != q[key + "_sha256"]:
                                issues.append(q["assessment_id"] + " invalid " + str(path))
                require(not issues, "\n".join(issues))
                result = population(data)
            else:
                result = run(args.manifest, args.out, args.archive, subjects)
        print(json.dumps(result, sort_keys=True, indent=2))
    except (OSError, KeyError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
