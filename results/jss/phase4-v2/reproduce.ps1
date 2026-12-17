# Run from the repository root. All checks use frozen evidence.
$ErrorActionPreference = 'Stop'
$env:Path = "$PWD\.venv\Scripts;$env:Path"
$env:PYTHONUTF8 = '1'
$env:PYTEST_ADDOPTS = '-o cache_dir=workspaces/pytest-cache-jss4-v2'

function Invoke-TeaStoreVerification {
    python @args
    if ($LASTEXITCODE -ne 0) { throw "Exit $LASTEXITCODE from python $args" }
}

Invoke-TeaStoreVerification tools/freeze_jss_phase4_v2.py
Invoke-TeaStoreVerification -m pytest tests/test_jss_phase4_v2.py tests/test_jss_phase4.py tests/test_jss_phase3.py -q
Invoke-TeaStoreVerification -m pytest
Invoke-TeaStoreVerification -m ruff check
Invoke-TeaStoreVerification -m mypy src tests tools
