"""Query the pinned text directly. This module consumes no graphs, verdicts or inventories."""

import json
import re
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

from completeness_pins import EVIDENCE, ROOT

from archdrift.experiments.acquisition import sha
from archdrift.experiments.evaluation import Row, encode, fingerprint


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_patch(before: str, after: str, patch: str, name: str) -> None:
    """Replay only the named descriptor hunks without invoking Git or touching the file."""
    marker = f"diff --git a/{name} b/{name}"
    parts = patch.split(marker)
    check(len(parts) <= 2, "Repeated descriptor patch")
    lines = before.splitlines()
    if len(parts) == 2:
        section = parts[1].split("\ndiff --git ", 1)[0]
        hunks = re.split(r"(?m)^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@.*\n", section)
        check(len(hunks) > 1, f"Missing descriptor hunk for {name}")
        for offset, body in zip(hunks[1::2], hunks[2::2], strict=True):
            start = int(offset) - 1
            old = [s[1:] for s in body.splitlines() if s.startswith((" ", "-"))]
            new = [s[1:] for s in body.splitlines() if s.startswith((" ", "+"))]
            check(lines[start : start + len(old)] == old, f"Unmatched preimage {name}")
            lines[start : start + len(old)] = new
    check(lines == after.splitlines(), f"Unmatched postimage {name}")


def context(spec: Row, record: Row, contract: Row, profile: Row, bindings: Row) -> Row:
    acquisition = record["source_acquisition"]
    meta = json.loads((ROOT / acquisition).read_bytes())
    system = spec["system"]
    mutant = record["role"] == "mutant"
    path = EVIDENCE / bindings[acquisition]
    digest = sha(ROOT / path)
    variant = spec["mutation"] if mutant else "baseline"
    check(
        (
            meta["system_id"],
            meta["commit"],
            meta["variant"],
            meta["descriptor_sha256"],
            meta["snapshot_sha256"],
            Path(meta["descriptor"]).name,
        )
        == (system, spec["pin"], variant, digest, sha(ROOT / record["snapshot"]), path.name),
        f"Acquisition mismatch {acquisition}",
    )
    if mutant:
        check(sha(ROOT / spec["patch"]) == meta["patch_sha256"], f"Patch mismatch {variant}")
        check_patch(
            (ROOT / EVIDENCE / system / "baseline" / path.name).read_text(encoding="utf8"),
            (ROOT / path).read_text(encoding="utf8"),
            (ROOT / spec["patch"]).read_text(encoding="utf8"),
            meta["descriptor"],
        )
    config = profile["non_runtime"]
    language = "aspire" if system == "eshop" else "compose"
    companions = []
    required = [meta["descriptor"]]
    if system == "astronomy-shop":
        required.append("compose.full.yaml")
        companions = ["compose.full.yaml", "address-defaults.json"]
    check(config[language]["files"] == required, "Incomplete descriptor bundle")
    conditions = dict(
        config=config[language],
        scope=profile["scope"],
        companions={n: sha(ROOT / EVIDENCE / system / n) for n in companions},
    )
    semantics = {k: v for k, v in contract.items() if k not in {"description", "rationale"}}
    identity = dict(
        system=system,
        revision=meta["commit"],
        sha256=digest,
        configuration=fingerprint(conditions),
        intent="DECLARED",
        projection="direct-" + language + "-v1",
        contract=contract["id"],
        type=contract["type"],
        query=encode(semantics),
    )
    return dict(
        validation_id="D-" + fingerprint(identity)[:16],
        **identity,
        artifact=path.as_posix(),
        descriptor=meta["descriptor"],
        companions=encode(conditions["companions"]),
    )


def compose_slot(
    text: str, source: str, target: str, relation: str, overlay: str, defaults: dict[str, str]
) -> tuple[bool, str]:
    """Read a single explicit slot from the archived, indented block syntax."""
    check(relation in {"CALLS", "DISCOVERS_VIA"}, "Unsupported selector")
    slot = (
        "REGISTRY_HOST"
        if relation == "DISCOVERS_VIA"
        else target.upper().replace("-", "_") + "_ADDR"
    )
    check(
        not re.search(
            r"(?m)^\s*(?:include|extends|env_file|profiles|<<)\s*:|[&*](?!logging\b)\w+",
            text + "\n" + overlay,
        ),
        "Indirect or conditional Compose syntax",
    )
    check(not re.search(rf"\b{slot}\b", overlay), "Possible overlay override")
    lines = text.splitlines()
    for name in (source, target):
        check(lines.count(f"  {name}:") == 1, f"Ambiguous endpoint {name}")
    start = lines.index(f"  {source}:")
    end = next(
        (i for i in range(start + 1, len(lines)) if re.match(r"^ {0,2}[\w-]+:", lines[i])),
        len(lines),
    )
    headers = [i for i in range(start, end) if lines[i].strip().startswith("environment:")]
    check(len(headers) == 1 and lines[headers[0]] == "    environment:", "Unsupported environment")
    first = headers[0]
    values: dict[str, tuple[str, int]] = {}
    last = first
    for i in range(first + 1, end):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^    [\w-]+:", line):
            break
        entry = re.fullmatch(r'      (?:- ([A-Z_0-9]+)(?:=(.+))?|([A-Z_0-9]+): "([^"]+)")', line)
        check(entry is not None, f"Unsupported environment line {i + 1}")
        assert entry
        key = entry[1] or entry[3]
        check(key not in values, f"Duplicate {key}")
        values[key] = (entry[2] or entry[4] or "", i + 1)
        last = i
    site = f"{source}.{slot} L{first + 1}-{last + 1}"
    if slot not in values:
        return False, site
    value, line_no = values[slot]
    if relation == "DISCOVERS_VIA":
        check(value == target, "Unresolved registry")
    else:
        if not value:
            value = Template(defaults[slot]).substitute(defaults)
        url = urlsplit(value if "://" in value else "//" + value)
        check(
            url.scheme in {"", "http", "https"}
            and url.hostname == target
            and bool(url.port)
            and not (url.path or url.query or url.fragment or url.username),
            "Unresolved service address",
        )
    return True, f"{site} at L{line_no}"


def project_slot(text: str, source: str, target: str) -> tuple[bool, str]:
    """Inspect one complete project statement and resolve its argument by variable definition."""
    prefix = re.sub(r"//[^\n]*", "", text.split("// Set UseFoundry", 1)[0])
    check(
        not re.search(r"(?m)^\s*#|/\*|\b(if|else|switch|for|foreach|while|try)\b", prefix)
        and text.count("WithReference") == prefix.count("WithReference")
        and text.count("AddProject") == prefix.count("AddProject"),
        "Conditional AppHost syntax",
    )
    lines = prefix.splitlines()

    def project(name: str) -> int:
        [i] = [i for i, s in enumerate(lines) if "AddProject<" in s and f'>("{name}"' in s]
        check(
            re.fullmatch(
                r'(?:var \w+ = )?builder\.AddProject<Projects\.\w+>\("[\w-]+"'
                r"(?:, launchProfileName)?\);?",
                lines[i],
            )
            is not None,
            "Indirect project initializer",
        )
        return i

    start, dest = project(source), project(target)
    binding = lines[dest].split(" = ")[0]
    check(binding.startswith("var "), "Unbound project")
    symbol = binding[4:]
    check(
        text.count("var " + symbol + " = ") == 1 and text.count(symbol + " = ") == 1,
        "Reassigned project",
    )
    [end] = [i for i in range(start, len(lines)) if lines[i].endswith(";")][:1]
    calls = []
    for line in lines[start + 1 : end + 1]:
        token = line.strip().removesuffix(";")
        if token in {
            '.WithEnvironment("IdentityUrl", identityEndpoint)',
            '.WithEnvironment("Identity__Url", identityEndpoint)',
        }:
            continue
        match = re.fullmatch(r"\.WithReference\((\w+)\)(?:\.WaitFor\(\w+\))?", token)
        check(match is not None, "Unsupported AppHost chain")
        assert match
        check(prefix.count(f"var {match[1]} = ") == 1, "Ambiguous resource")
        calls.append(match[1])
    check(len(set(calls)) == len(calls) and end > start, "Ambiguous reference")
    return symbol in calls, f"{source} L{start + 1}-{end + 1}, {symbol} L{dest + 1}"


def direct_check(item: Row, domain: Row) -> tuple[str, str]:
    """Return a bounded reference finding or decline unsupported syntax."""
    q = json.loads(item["query"])
    text = (ROOT / item["artifact"]).read_text(encoding="utf-8-sig")
    overlay = ""
    defaults: dict[str, str] = {}
    locations = []
    if item["system"] == "astronomy-shop":
        folder = ROOT / EVIDENCE / item["system"]
        overlay = (folder / "compose.full.yaml").read_text(encoding="utf8")
        for line in json.loads((folder / "address-defaults.json").read_bytes())["lines"]:
            key, value = line.split("=", 1)
            check(key not in defaults, "Ambiguous default")
            defaults[key] = value

    def present(src: str, rel: str, dst: str) -> bool:
        kind = "REGISTRY" if rel == "DISCOVERS_VIA" else "SERVICE"
        check(domain[src] == "SERVICE" and domain[dst] == kind and src != dst, "Outside domain")
        if item["system"] == "eshop":
            check(rel == "CALLS", "Outside project language")
            found, site = project_slot(text, src, dst)
        else:
            found, site = compose_slot(text, src, dst, rel, overlay, defaults)
        locations.append(site)
        return found

    try:
        src, dst = q["source"], q["target"]
        if q["type"] == "MEDIATION" and q["forbid_direct"]:
            via = q["mediator"]
            first = present(src, q["source_to_mediator_relation"], via)
            second = present(via, q["mediator_to_target_relation"], dst)
            bypass = present(src, q["direct_relation"], dst)
            ok = first and second and not bypass
        else:
            check(q["type"] in {"REQUIRED_RELATION", "FORBIDDEN_RELATION"}, "Unsupported policy")
            ok = present(src, q["relation"], dst) == (q["type"] == "REQUIRED_RELATION")
    except (KeyError, ValueError) as exc:
        return "", f"Unresolved query ({exc})"
    return ("SATISFIED" if ok else "VIOLATED"), " | ".join(locations)
