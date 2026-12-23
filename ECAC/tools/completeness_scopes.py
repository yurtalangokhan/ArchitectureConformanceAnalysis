"""Independently enumerate bounded declaration languages. No contracts or labels here."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from completeness_pins import EVIDENCE, ROOT

from archdrift.analysis.coverage import CompleteSlice
from archdrift.analysis.ecac import Intent, Policy
from archdrift.analysis.fusion import ReconstructionResult, reconstruct_observed_graph
from archdrift.analysis.normalize import CanonicalNodeCandidate, canonicalize_observation
from archdrift.experiments.acquisition import sha
from archdrift.experiments.corpus import PROFILE
from archdrift.experiments.evaluation import Row, fingerprint
from archdrift.experiments.evidence_snapshot import load_observation_snapshot
from archdrift.model.evidence import EvidenceRecord, EvidenceType
from archdrift.model.graph import ReconstructionMode, RelationType

CALL = RelationType.CALLS
DISCOVERY = RelationType.DISCOVERS_VIA
type Inventory = dict[tuple[str, RelationType], dict[str, str]]
type Domain = dict[str, str]


def unique_pairs(items: list[tuple[str, str]]) -> dict[str, str]:
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate declarations")
    return dict(items)


def services(text: str) -> Row:
    # Reject ambiguous YAML before the normal loader could flatten or overwrite keys.
    def inspect(node: yaml.Node) -> None:
        if isinstance(node, yaml.MappingNode):
            keys = [k.value for k, _ in node.value]
            if len(set(keys)) != len(keys) or "<<" in keys:
                raise ValueError("Duplicate or merged keys")
            for _, child in node.value:
                inspect(child)
        elif isinstance(node, yaml.SequenceNode):
            for item in node.value:
                inspect(item)

    if re.search(r"(?m)^\s*(?:include|extends|env_file|profiles|<<)\s*:", text):
        raise ValueError("Indirect or conditional Compose scope")
    tree = yaml.compose(text, Loader=yaml.SafeLoader)
    if tree is None:
        raise ValueError("Empty document")
    inspect(tree)
    loaded = yaml.safe_load(text)
    if (
        not isinstance(loaded, dict)
        or "include" in loaded
        or not isinstance(loaded.get("services"), dict)
    ):
        raise ValueError("Missing service declarations")
    result: Row = loaded["services"]
    if any(
        not isinstance(v, dict)
        or not isinstance(k, str)
        or not re.fullmatch(r"[\w-]+", k)
        or set(v) & {"profiles", "extends", "env_file"}
        for k, v in result.items()
    ):
        raise ValueError("Unsupported service declaration")
    return result


def environment(service: Row) -> dict[str, str]:
    env = service.get("environment", {})
    if isinstance(env, dict) and all(
        isinstance(k, str) and re.fullmatch(r"[A-Za-z_]\w*", k) and isinstance(v, str)
        for k, v in env.items()
    ):
        return dict(env)
    if not isinstance(env, list) or not all(isinstance(v, str) for v in env):
        raise ValueError("Unsupported environment syntax")
    entries = []
    for line in env:
        name, sep, value = line.partition("=")
        if not re.fullmatch(r"[A-Za-z_]\w*", name) or (sep and not value):
            raise ValueError("Ambiguous binding")
        entries.append((name, value))
    return unique_pairs(entries)


def compose_inventory(
    text: str, domain: Domain, *, overlay: str | None = None, defaults: dict[str, str] | None = None
) -> Inventory:
    """Only named service-address slots and explicit registry bindings are in this language."""
    base = services(text)
    sources = {k for k, v in domain.items() if v == "SERVICE"}
    address = {s.upper().replace("-", "_") + "_ADDR": s for s in sources}
    if len(address) != len(sources):
        raise ValueError("Ambiguous address keys")
    if overlay is not None:
        if defaults is None:
            raise ValueError("Missing pinned address defaults")
        extra = services(overlay)
        for service in extra.values():
            if set(environment(service)) & address.keys():
                raise ValueError("Overriding service address")
        # New services in the overlay can host declarations. No override of selected slots.
        base = {**extra, **base}
    if not sources <= base.keys():
        raise ValueError("Missing profile service")
    out: Inventory = {}
    for source in sorted(sources):
        fields = environment(base[source])
        calls = out[source, CALL] = {}
        for key, target in sorted(address.items()):
            if key not in fields:
                continue
            value = fields[key]
            if not value and defaults is not None:
                value = defaults.get(key, "")
                value = re.sub(r"\$\{(\w+)\}", lambda m: defaults.get(m[1], m[0]), value)
            match = re.fullmatch(r"(?:https?://)?([\w-]+):([0-9]+)", value)
            if not match or match[1] != target or not 0 < int(match[2]) < 65536:
                raise ValueError(f"Unresolved or inconsistent binding {source}/{key}")
            if source != target:
                calls[target] = f"services.{source}.environment.{key}"
        if "REGISTRY" in domain.values():
            bindings = out[source, DISCOVERY] = {}
            if "REGISTRY_HOST" in fields:
                host = fields["REGISTRY_HOST"]
                if host not in base or domain.get(host) != "REGISTRY":
                    raise ValueError("Unresolved registry host")
                bindings[host] = f"services.{source}.environment.REGISTRY_HOST"
    return out


PROJECT = re.compile(
    r'(?m)^(?:var (\w+) = )?builder\.AddProject<Projects\.\w+>\("([\w-]+)"'
    r"(?:, launchProfileName)?\)([^;]*);"
)
RESOURCE = re.compile(
    r"(?m)^var (\w+) = (?:builder\.Add(?:Redis|RabbitMQ|Postgres)|"
    r'postgres\.AddDatabase)\("([\w-]+)"\)'
)
REFERENCE = re.compile(r"\.WithReference\((\w+)\)")


def aspire_inventory(text: str, domain: Domain) -> Inventory:
    """A finite grammar for direct calls in the pinned unconditional project initializers."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    prefix = text.split("// Set UseFoundry", 1)[0]
    code = re.sub(r"//[^\n]*", "", prefix)
    if re.search(r"/\*|(?m:^\s*#)|\b(?:if|else|for|while|switch|foreach|try)\b", code):
        raise ValueError("Conditional or unsupported initializer")
    projects = list(PROJECT.finditer(prefix))
    if not projects or text.count("AddProject") != len(projects):
        raise ValueError("Unsupported project syntax")
    ids = {m[2] for m in projects}
    if len(ids) != len(projects) or any(domain.get(i) != "SERVICE" for i in ids):
        raise ValueError("Ambiguous project or non-service mapping")
    refs = unique_pairs([(m[1], m[2]) for m in projects if m[1]] + RESOURCE.findall(prefix))
    for key in refs:
        if len(re.findall(r"\b" + re.escape(key) + r"\s*=(?!=)", text)) != 1:
            raise ValueError("Reassigned resource")
    found = 0
    out: Inventory = {}
    for m in projects:
        source = m[2]
        calls = out[source, CALL] = {}
        for line in m[3].splitlines():
            token = line.strip()
            if not token:
                continue
            ref = REFERENCE.match(token)
            if ref:
                if not re.fullmatch(r"(?:\.WaitFor\(\w+\))?", token[ref.end() :]):
                    raise ValueError("Unsupported reference chain")
                if ref[1] not in refs:
                    raise ValueError("Unresolved project reference")
                found += 1
                target = refs[ref[1]]
                if target in ids:
                    if target in calls:
                        raise ValueError("Duplicate project reference")
                    number = text.count("\n", 0, m.start(3) + m[3].index(ref[0])) + 1
                    calls[target] = f"line:{number}:WithReference"
            elif not re.fullmatch(
                r'\.(?:WithExternalHttpEndpoints\(\)|WithHttpHealthCheck\("/health"\)|'
                r'WithEnvironment\("[\w_]+", identityEndpoint\)|WaitFor\(\w+\)|'
                r"WithUrls\(c => c\.Urls\.ForEach\(u => u\.DisplayText = "
                r'\$"Online Store \(\{u\.Endpoint\?\.EndpointName\}\)"\)\))',
                token,
            ):
                raise ValueError("Unsupported initializer operation")
    if found != text.count("WithReference"):
        raise ValueError("Unaccounted reference outside direct initializer grammar")
    return out


@dataclass(frozen=True)
class Authority:
    system: str
    variant: str
    revision: str
    acquisition: str
    snapshot: str
    artifact: str
    digest: str
    companions: dict[str, str]
    domain: Domain
    inventory: Inventory

    @property
    def scope(self) -> str:
        return "declarations-v1-" + fingerprint(
            [
                self.system,
                self.variant,
                self.revision,
                self.acquisition,
                self.snapshot,
                self.artifact,
                self.digest,
                self.companions,
            ]
        )

    @property
    def kind(self) -> EvidenceType:
        return (
            EvidenceType.REPOSITORY_CONFIG
            if self.system == "eshop"
            else EvidenceType.DEPLOYMENT_CONFIG
        )

    def admits(self, record: EvidenceRecord) -> bool:
        if record.type != self.kind:
            return False
        expected = (
            "src/eShop.AppHost/Program.cs"
            if self.system == "eshop"
            else "scan/compose.resolved.json"
        )
        if record.artifact != expected or not record.locator:
            raise ValueError("Unbound declaration support")
        name = record.locator.split(".")[-1]
        if self.system == "eshop":
            return record.locator.endswith(":WithReference")
        return name == "REGISTRY_HOST" or name in {
            k.upper().replace("-", "_") + "_ADDR" for k, v in self.domain.items() if v == "SERVICE"
        }

    def project(self) -> ReconstructionResult:
        # Disjoint metadata protects the normal declared and structural policies, even
        # when both use the same case. Never synthesize an edge from the inventory.
        keep = []
        frozen = load_observation_snapshot(ROOT / self.snapshot)
        if (frozen.system_id, frozen.variant) != (self.system, self.variant):
            raise ValueError("Unexpected snapshot identity")
        for observation in frozen.observations:
            item = canonicalize_observation(observation)
            records = tuple(
                e
                for e in item.evidence
                if e.type == self.kind
                and (isinstance(item, CanonicalNodeCandidate) or self.admits(e))
            )
            if records:
                keep.append(item.model_copy(update={"evidence": records}))
        return reconstruct_observed_graph(
            system_id=self.system,
            variant=self.scope,
            revision=self.revision,
            candidates=tuple(keep),
            mode=ReconstructionMode.NON_RUNTIME,
        )

    def issue(self, graph: ReconstructionResult) -> tuple[CompleteSlice, ...]:
        meta = graph.graph.metadata
        if (meta.system_id, meta.variant, meta.revision) != (
            self.system,
            self.scope,
            self.revision,
        ):
            raise ValueError("Scope mismatch")
        if (
            authority(self.system, self.variant, self.revision, self.snapshot) != self
            or sha(ROOT / self.artifact) != self.digest
            or any(sha(ROOT / name) != digest for name, digest in self.companions.items())
        ):
            raise ValueError("Artifact mismatch")
        result = []
        for support in graph.relation_support:
            src, kind, dst = support.relation.identity
            site = self.inventory.get((src, kind), {}).get(dst)
            if site and {e.locator for e in support.evidence} != {site}:
                raise ValueError("Observed declaration has an inconsistent locator")
        for (source, relation), targets in sorted(self.inventory.items()):
            boundary = sorted(
                t
                for t, kind in self.domain.items()
                if kind == ("REGISTRY" if relation == DISCOVERY else "SERVICE")
                and t != source
                and (self.system != "eshop" or (t, CALL) in self.inventory)
            )
            locator = (
                f"AddProject/{source}/initializer/WithReference(project)"
                if self.system == "eshop"
                else f"services.{source}.environment."
                + ("REGISTRY_HOST" if relation == DISCOVERY else "<service>_ADDR")
            )
            proof = EvidenceRecord(
                type=self.kind,
                artifact=self.artifact,
                locator=locator,
                attributes=dict(
                    sha256=self.digest,
                    scope=self.scope,
                    acquisition=self.acquisition,
                    boundary=boundary,
                    inventory=targets,
                ),
            )
            result.append(
                CompleteSlice(
                    graph=meta,
                    scope_id=self.scope,
                    source=source,
                    relation=relation,
                    target=None,
                    inventory=tuple((source, relation, t) for t in sorted(targets)),
                    proof=proof,
                    justification=(
                        "Every explicit direct project reference in the unconditional initializer "
                        "is accounted for by a unique project or infrastructure declaration."
                        if self.system == "eshop"
                        else "All named slots of the finite service profile checked in the literal "
                        "environment map with unique keys, fixed resolution and no overrides."
                    ),
                )
            )
        return tuple(result)

    def policy(self) -> Policy:
        return Policy(scope_id=self.scope, intent=Intent.DECLARED)


def authority(system: str, variant: str, revision: str, snapshot: str) -> Authority:
    record = Path(snapshot).with_name("acquisition.json").as_posix()
    bindings = json.loads((ROOT / EVIDENCE / "bindings.json").read_bytes())
    if record not in bindings:
        raise ValueError("No acquisition descriptor binding")
    meta = json.loads((ROOT / record).read_bytes())
    artifact = (EVIDENCE / bindings[record]).as_posix()
    digest = sha(ROOT / artifact)
    if (system, variant, revision, digest, sha(ROOT / snapshot)) != (
        meta["system_id"],
        meta["variant"],
        meta["commit"],
        meta["descriptor_sha256"],
        meta["snapshot_sha256"],
    ) or Path(meta["descriptor"]).name != Path(artifact).name:
        raise ValueError("Artifact identity or role mismatch")
    profile = yaml.safe_load((ROOT / PROFILE).read_bytes())["subjects"][system]
    domain = profile["scope"]["node_types"]
    files = profile["non_runtime"].get("compose", profile["non_runtime"].get("aspire"))["files"]
    required = [meta["descriptor"]]
    sources = [PROFILE.as_posix(), snapshot, record]
    text = (ROOT / artifact).read_text(encoding="utf-8-sig")
    if system == "eshop":
        inventory = aspire_inventory(text, domain)
    elif system == "astronomy-shop":
        required.append("compose.full.yaml")
        layer = EVIDENCE / system / "compose.full.yaml"
        env = EVIDENCE / system / "address-defaults.json"
        sources.extend([layer.as_posix(), env.as_posix()])
        lines = json.loads((ROOT / env).read_bytes())["lines"]
        defaults = unique_pairs(
            [(line.partition("=")[0], line.partition("=")[2]) for line in lines]
        )
        inventory = compose_inventory(
            text, domain, overlay=(ROOT / layer).read_text(encoding="utf-8"), defaults=defaults
        )
    else:
        inventory = compose_inventory(text, domain)
    if files != required:
        raise ValueError("Incomplete descriptor set")
    return Authority(
        system,
        variant,
        revision,
        record,
        snapshot,
        artifact,
        digest,
        {p: sha(ROOT / p) for p in sources},
        domain,
        inventory,
    )
