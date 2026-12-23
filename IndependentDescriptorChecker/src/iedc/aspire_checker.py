"""Recognize top-level Aspire initializers without running the AppHost."""

from collections import defaultdict
from collections.abc import Iterator

import tree_sitter_c_sharp
from tree_sitter import Language, Node, Parser

from .models import Inspection, Row, Term

CSHARP = Language(tree_sitter_c_sharp.language())
SKIP = {
    "lambda_expression",
    "anonymous_method_expression",
    "local_function_statement",
    "class_declaration",
    "method_declaration",
}
INFRA = {"AddRedis", "AddRabbitMQ", "AddPostgres", "AddDatabase", "AddYarp"}


def walk(node: Node) -> Iterator[Node]:
    if node.type in SKIP:
        return
    yield node
    for child in node.named_children:
        yield from walk(child)


def text(node: Node | None) -> str:
    return (node.text or b"").decode() if node else ""


def field(node: Node, name: str) -> Node:
    value = node.child_by_field_name(name)
    if value is None:
        raise ValueError("missing " + name)
    return value


def chain(node: Node) -> tuple[Node, list[tuple[str, Node]]]:
    calls = []
    while node.type == "invocation_expression":
        fn = field(node, "function")
        if fn.type != "member_access_expression":
            break
        name = field(fn, "name")
        if name.type == "generic_name":
            name = name.named_children[0]
        calls.append((text(name), node))
        node = field(fn, "expression")
    return node, calls[::-1]


def arguments(node: Node) -> list[Node]:
    return [arg for arg in field(node, "arguments").named_children if arg.type == "argument"]


def values(arg: Node) -> list[Node]:
    return [child for child in arg.named_children if child.type != "comment"]


def project(node: Node) -> str:
    args = arguments(node)
    if args and len(values(args[0])) == 1:
        value = values(args[0])[0]
        if value.type == "string_literal" and "\\" not in text(value):
            return text(value)[1:-1]
    return ""


def initializer(node: Node) -> tuple[str, bool]:
    parent = node.parent
    variable = ""
    if parent and parent.type == "variable_declarator":
        variable = text(field(parent, "name"))
        parent = parent.parent
        if parent and parent.type == "variable_declaration":
            parent = parent.parent
    elif parent and parent.type == "assignment_expression":
        variable = text(field(parent, "left"))
        parent = parent.parent
    if parent and parent.type in {"expression_statement", "local_declaration_statement"}:
        return variable, bool(parent.parent and parent.parent.type == "global_statement")
    return variable, False


def inspect(term: Term, profile: Row, files: dict[str, bytes], primary: str) -> Inspection:
    if term.relation != "CALLS":
        return Inspection(issues=["UNSUPPORTED_CONTRACT " + term.relation])
    if primary not in files:
        return Inspection(issues=["MISSING_ARTIFACT " + primary])
    try:
        files[primary].decode("utf-8-sig")
    except UnicodeError:
        return Inspection(issues=["PARSE_ERROR invalid UTF-8 " + primary])
    root = Parser(CSHARP).parse(files[primary]).root_node
    if root.has_error:
        bad = next((n for n in walk(root) if n.is_error or n.is_missing), root)
        return Inspection(issues=[f"PARSE_ERROR {primary}:{bad.start_point.row + 1}"])
    try:
        return scan(root, term, primary)
    except (ValueError, RecursionError, UnicodeError) as exc:
        return Inspection(issues=[f"UNSUPPORTED_SYNTAX {primary} {type(exc).__name__}"])


def scan(root: Node, term: Term, file: str) -> Inspection:
    report = Inspection(slots=[f"{file} {term.source} AddProject initializer / WithReference"])
    bindings: dict[str, list[str]] = defaultdict(list)
    projects: dict[str, list[list[tuple[str, Node]]]] = defaultdict(list)
    assigned: dict[str, int] = defaultdict(int)
    detached: list[tuple[str, Node, bool]] = []

    def loc(node: Node) -> str:
        member = field(node, "function").child_by_field_name("name")
        point = (member or node).start_point
        return f"{file}:{point.row + 1}:{point.column + 1}"

    for node in walk(root):
        if node.type == "variable_declarator" and any(c.type == "=" for c in node.children):
            assigned[text(field(node, "name"))] += 1
        if node.type == "assignment_expression":
            assigned[text(field(node, "left"))] += 1
        if node.type != "invocation_expression":
            continue
        if (
            node.parent
            and node.parent.type == "member_access_expression"
            and node.parent.parent
            and node.parent.parent.type == "invocation_expression"
        ):
            continue
        receiver, calls = chain(node)
        if not calls:
            if "WithReference" in text(field(node, "function")) or "AddProject" in text(
                field(node, "function")
            ):
                report.issues.append("UNSUPPORTED_SYNTAX indirect call " + loc(node))
            continue
        variable, direct = initializer(node)
        first, add = calls[0]
        if first in INFRA and variable and direct:
            bindings[variable].append("#infrastructure")
        if first != "AddProject":
            for name, call in calls:
                if name == "WithReference":
                    detached.append((text(receiver), call, direct))
                if name == "AddProject":
                    report.issues.append("UNSUPPORTED_SYNTAX nested AddProject " + loc(call))
            continue
        name = project(add)
        if not name or receiver.type != "identifier":
            report.issues.append("UNSUPPORTED_SYNTAX dynamic AddProject " + loc(add))
            continue
        if not direct:
            if name in {term.source, term.target}:
                report.issues.append("UNSUPPORTED_SYNTAX conditional AddProject " + loc(add))
            continue
        projects[name].append(calls)
        if variable:
            bindings[variable].append(name)
        if name in {term.source, term.target}:
            report.slots.append(f"{loc(add)} AddProject {name} {variable}".rstrip())

    for name in (term.source, term.target):
        if len(projects[name]) != 1:
            code = "AMBIGUOUS_TARGET" if projects[name] else "UNRESOLVED_PROJECT"
            report.issues.append(f"{code} {name}")
    for receiver_name, call, direct in detached:
        if not direct and term.source in bindings[receiver_name]:
            report.issues.append("UNSUPPORTED_SYNTAX conditional WithReference " + loc(call))

    if len(projects[term.source]) != 1:
        return report
    for method, call in projects[term.source][0]:
        if method != "WithReference":
            continue
        location = loc(call)
        args = arguments(call)
        report.slots.append(f"{location} WithReference")
        if len(args) != 1 or len(values(args[0])) != 1 or values(args[0])[0].type != "identifier":
            report.issues.append("UNSUPPORTED_SYNTAX reference argument " + location)
            continue
        key = text(values(args[0])[0])
        resolved = bindings[key]
        report.slots[-1] += " " + key
        if not resolved:
            report.issues.append(f"UNRESOLVED_VARIABLE {key} {location}")
        elif len(resolved) != 1 or assigned[key] != 1:
            report.issues.append(f"AMBIGUOUS_TARGET {key} {location}")
        elif resolved[0] == term.target and len(projects[term.target]) == 1:
            report.matches.append(f"{location} WithReference({key}) -> {term.target}")
    return report
