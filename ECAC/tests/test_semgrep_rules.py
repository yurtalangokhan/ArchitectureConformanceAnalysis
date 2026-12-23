from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_astronomy_shop_semgrep_rules_exist() -> None:
    packs = PROJECT_ROOT / "rules" / "semgrep" / "packs"
    for filename in ("go-grpc.yaml", "python-grpc.yaml", "typescript-network.yaml"):
        assert (packs / filename).is_file()


