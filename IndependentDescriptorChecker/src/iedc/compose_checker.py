"""Inspect one bounded service environment directly, retaining YAML line numbers."""

import re
from pathlib import Path
from urllib.parse import urlsplit

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.constructor import DuplicateKeyError
from ruamel.yaml.error import YAMLError

from .models import Inspection, Row, Term

VARIABLE = re.compile(r"\$\{([A-Za-z_]\w*)\}")


def mapping(value: object) -> CommentedMap:
    if not isinstance(value, CommentedMap) or value.merge:
        raise ValueError("UNSUPPORTED_SYNTAX expected unmerged YAML mapping")
    return value


def entries(env: object, file: str) -> list[tuple[str, object, str]]:
    result: list[tuple[str, object, str]] = []
    if isinstance(env, CommentedMap):
        for key, value in mapping(env).items():
            if not isinstance(key, str):
                raise TypeError("UNSUPPORTED_SYNTAX environment key")
            result.append((key, value, f"{file}:{env.lc.key(key)[0] + 1}"))
    elif isinstance(env, CommentedSeq):
        for i, item in enumerate(env):
            if not isinstance(item, str):
                raise TypeError("UNSUPPORTED_SYNTAX environment list")
            name, sep, text = item.partition("=")
            if not name or name.strip() != name or ":" in name:
                raise TypeError("UNSUPPORTED_SYNTAX environment import")
            result.append((name, text if sep else None, f"{file}:{env.lc.item(i)[0] + 1}"))
    else:
        raise TypeError("UNSUPPORTED_SYNTAX environment must be a list or mapping")
    return result


def expand(
    raw: str,
    defaults: dict[str, list[tuple[str, str]]],
    locations: list[str],
    stack: tuple[str, ...] = (),
) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match[1]
        bindings = defaults.get(key, [])
        if not bindings or key in stack:
            raise ValueError("UNRESOLVED_VARIABLE " + key)
        if len(bindings) > 1:
            raise ValueError("CONFLICTING_BINDINGS " + key)
        text, location = bindings[0]
        locations.append(location + " " + key)
        return expand(text, defaults, locations, stack + (key,))

    result = VARIABLE.sub(replace, raw)
    if "$" in result:
        raise ValueError("UNRESOLVED_VARIABLE unsupported interpolation")
    return result


def resolve(address: str, profile: Row, registry: bool) -> str:
    if not address or any(c.isspace() for c in address) or address.endswith(":"):
        raise ValueError("UNSUPPORTED_SYNTAX malformed endpoint")
    try:
        parsed = urlsplit(address if "://" in address else "//" + address)
        host, port = parsed.hostname, parsed.port
    except (TypeError, ValueError) as exc:
        raise ValueError("UNSUPPORTED_SYNTAX malformed endpoint") from exc
    if (
        not host
        or parsed.scheme not in {"", "http", "https"}
        or parsed.username is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
        or port == 0
    ):
        raise ValueError("UNSUPPORTED_SYNTAX unsupported endpoint")
    names = profile["registries" if registry else "services"]
    candidates = [s for s in names if host == s or host in profile["aliases"].get(s, [])]
    if len(candidates) != 1:
        raise ValueError(("AMBIGUOUS_TARGET " if candidates else "UNRESOLVED_TARGET ") + host)
    return str(candidates[0])


def inspect(term: Term, profile: Row, files: dict[str, bytes], primary: str) -> Inspection:
    if primary not in files:
        return Inspection(issues=["MISSING_ARTIFACT " + primary])
    report = Inspection()
    defaults: dict[str, list[tuple[str, str]]] = {}
    members = {Path(path).name: path for path in files}
    registry = term.relation == "DISCOVERS_VIA"
    if (
        registry
        and not profile.get("registry_key")
        or term.relation not in {"CALLS", "DISCOVERS_VIA"}
    ):
        return Inspection(issues=["UNSUPPORTED_CONTRACT " + term.relation])
    keys = (
        {profile["registry_key"]}
        if registry
        else {s.upper().replace("-", "_") + "_ADDR" for s in profile["services"]}
    )
    declarations: dict[str, list[tuple[object, str]]] = {}
    found = False
    path = primary
    try:
        for role in ("overlay", "env"):
            if role in profile and profile[role] not in members:
                return Inspection(issues=["MISSING_ARTIFACT " + profile[role]])
        if "env" in profile:
            path = members[profile["env"]]
            for number, line in enumerate(files[path].decode("utf-8-sig").splitlines(), 1):
                name, sep, value = line.partition("=")
                if sep and not name.startswith("#"):
                    defaults.setdefault(name.strip(), []).append(
                        (value.strip(), f"{path}:{number}")
                    )
        paths = [primary]
        if "overlay" in profile:
            paths.append(members[profile["overlay"]])
        for path in paths:
            yaml = YAML(typ="rt")
            yaml.allow_duplicate_keys = False
            root = mapping(yaml.load(files[path].decode("utf-8-sig")))
            if "include" in root:
                report.issues.append("UNSUPPORTED_SYNTAX include " + path)
            services = mapping(root.get("services"))
            report.slots.append(
                f"{path} services.{term.source}.environment {','.join(sorted(keys))}"
            )
            if term.source not in services:
                continue
            found = True
            service = mapping(services[term.source])
            if "env_file" in service:
                report.issues.append("UNSUPPORTED_SYNTAX env_file " + term.source)
            if "extends" in service:
                report.issues.append("UNSUPPORTED_SYNTAX extends " + term.source)
            if "environment" not in service:
                continue
            for key, raw, location in entries(service["environment"], path):
                if key in keys:
                    declarations.setdefault(key, []).append((raw, location))
                    report.slots.append(f"{location} {key}")
    except DuplicateKeyError as exc:
        return Inspection(
            report.slots, issues=[f"DUPLICATE_KEY {path}:{exc.problem_mark.line + 1}"]
        )
    except (YAMLError, UnicodeError, RecursionError) as exc:
        return Inspection(report.slots, issues=[f"PARSE_ERROR {path} {type(exc).__name__}"])
    except (TypeError, ValueError) as exc:
        return Inspection(report.slots, issues=[f"{exc} {path}"])
    if not found:
        report.issues.append("UNRESOLVED_SOURCE " + term.source)

    for key, values in sorted(declarations.items()):
        resolved = []
        errors = []
        for raw, location in values:
            locations: list[str] = []
            try:
                if raw is not None and not isinstance(raw, str):
                    raise ValueError("UNSUPPORTED_SYNTAX non-string address")
                endpoint = expand(
                    raw if isinstance(raw, str) else "${" + key + "}", defaults, locations
                )
                target = resolve(endpoint, profile, registry)
                resolved.append((endpoint, target, location))
            except (TypeError, ValueError) as exc:
                errors.append(f"{exc} at {location} {key}")
            report.slots.extend(locations)
        report.issues.extend(errors)
        if errors or len({v for v, _, _ in resolved}) != 1:
            if len(values) > 1:
                report.issues.append("CONFLICTING_BINDINGS " + key)
            continue
        for _, target, location in resolved:
            if target == term.target:
                report.matches.append(f"{location} {key} -> {target}")
    return report
