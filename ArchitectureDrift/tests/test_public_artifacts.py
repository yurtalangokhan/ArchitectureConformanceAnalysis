"""Check recorded identities, public paths and the boundaries of metadata redaction."""

import json
import re
from pathlib import Path

from archdrift.experiments.acquisition import sha
from archdrift.experiments.recorded_paths import RECORDED_PARENT, published_path, recorded_id

ROOT = Path(__file__).resolve().parents[1]
METADATA = ROOT / "evidence/study/public-metadata.json"


def test_original_capture_hashes_and_public_metadata() -> None:
    ledger = json.loads(METADATA.read_bytes())
    for path, entry in ledger.items():
        assert Path(path).name in {"start.json", "run.log.txt", "attempts.json"}
        assert sha(ROOT / path) == entry["public_sha256"]
        content = (ROOT / path).read_bytes()
        assert entry["user_path_replacements"] == content.count(b"<user>") > 0
        assert not re.search(rb"(?i)[a-z]:[\\/]+users[\\/]+(?![\\/]|<user>)", content)

    original = json.loads((ROOT / RECORDED_PARENT).read_bytes())
    for identifier, digest in original.items():
        if not identifier.startswith("evidence/"):
            continue
        path = published_path(identifier)
        assert recorded_id(path) == identifier
        if path in ledger:
            assert ledger[path]["recorded_sha256"] == digest
        else:
            assert sha(ROOT / path) == digest


def test_runtime_witness_ids_resolve_to_distributed_traces() -> None:
    archive = ROOT / "results/study/evaluation-v1"
    witnesses = json.loads((archive / "witnesses.json").read_bytes())
    paths = {v["artifact"] for v in witnesses.values() if v["type"] == "RUNTIME_TRACE"}
    assert paths
    for identifier in paths:
        path = published_path(identifier)
        assert (ROOT / path).is_file()
        assert recorded_id(path) == identifier
