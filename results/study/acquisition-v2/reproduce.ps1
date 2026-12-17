# Run from the repository root. All checks use frozen evidence.
$ErrorActionPreference = 'Stop'
$env:Path = "$PWD\.venv\Scripts;$env:Path"
$env:PYTHONUTF8 = '1'
$env:PYTEST_ADDOPTS = '-o cache_dir=workspaces/pytest-cache-supplement'

function Invoke-TeaStoreVerification {
    python @args
    if ($LASTEXITCODE -ne 0) { throw "Exit $LASTEXITCODE from python $args" }
}

Invoke-TeaStoreVerification tools/freeze_supplement.py
Invoke-TeaStoreVerification -m pytest tests/test_supplement.py tests/test_acquisition.py tests/test_ablations.py -q
Invoke-TeaStoreVerification -m pytest
Invoke-TeaStoreVerification -m ruff check
Invoke-TeaStoreVerification -m mypy src tests tools
