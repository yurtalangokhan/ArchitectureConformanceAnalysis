"""Translate immutable capture identifiers at the repository boundary.

Evidence fingerprints and the two specification locks include the original IDs.
Only the listed study roots moved. A capture ID is never a filesystem redirect.
"""

from pathlib import Path

# The supplement pinned the first acquisition manifest before the public layout changed.
RECORDED_PARENT = Path("results/study/acquisition-v1/recorded-hashes.json")
_PARENT_ID = "results/jss/phase4-v1/hashes.json"
_PREFIXES = {
    f"{group}/study/{name}/": f"{group}/jss/{version}/"
    for group in ("cases", "evidence", "mutations", "results")
    for name, version in (
        ("baseline-v1", "phase1-v1"),
        ("ablation-v1", "phase3-v1"),
        ("acquisition-v1", "phase4-v1"),
        ("acquisition-v2", "phase4-v2"),
    )
}


def recorded_id(path: str) -> str:
    """Preserve the exact identifier used when measuring and hashing the inputs."""
    if path == RECORDED_PARENT.as_posix():
        return _PARENT_ID
    for current, original in _PREFIXES.items():
        if path.startswith(current):
            return original + path[len(current) :]
    return path


def published_path(identifier: str) -> str:
    """Locate a locked input or an archived witness in the public checkout."""
    if identifier == _PARENT_ID:
        return RECORDED_PARENT.as_posix()
    for current, original in _PREFIXES.items():
        if identifier.startswith(original):
            return current + identifier[len(original) :]
    return identifier
