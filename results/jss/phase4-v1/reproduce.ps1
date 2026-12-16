# Run from the repository root. The default action is offline verification.
param([switch]$Acquire)

$ErrorActionPreference = 'Stop'
$env:Path = "$PWD\.venv\Scripts;$PWD\workspaces\tools\aspire;$env:Path"
$env:PYTHONUTF8 = '1'
$env:SEMGREP_SEND_METRICS = 'off'
$env:SEMGREP_ENABLE_VERSION_CHECK = '0'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'

function Invoke-PhaseFourPython {
    python @args
    if ($LASTEXITCODE -ne 0) { throw "Exit $LASTEXITCODE from python $args" }
}

if ($Acquire) {
    if (Test-Path -LiteralPath 'results/jss/phase4-v1/hashes.json') {
        throw 'Phase 4 is frozen. Use the default offline verification.'
    }
    Invoke-PhaseFourPython -c "from pathlib import Path; from archdrift.experiments.phase4 import verify_inputs; print(len(verify_inputs(Path.cwd())))"
    foreach ($id in 'TS-M06','TS-M07','TS-M08','TS-M09','TS-M10',
                    'ES-M06','ES-M07','ES-M08','ES-M09','ES-M10','ES-M11',
                    'AS-M07','AS-M08','AS-M09','AS-M10','AS-M11') {
        $system = @{'AS'='astronomy-shop';'ES'='eshop';'TS'='teastore'}[$id.Substring(0,2)]
        if (!(Test-Path -LiteralPath "workspaces/records/$system/$id.json")) {
            Invoke-PhaseFourPython tools/prepare_mutant.py --mutation $id
        }
    }
    Invoke-PhaseFourPython tools/acquire_jss_phase4.py
    foreach ($profile in 'tea','tea-extra','shop','core','proxy','full') {
        python tools/execute_jss_phase4.py $profile
        if ($LASTEXITCODE -ne 0) { Write-Warning "Review the operational log for $profile" }
    }
    Invoke-PhaseFourPython tools/freeze_jss_phase4.py --progress
    # After recording all diagnosed exclusions and finishing any permitted retries
    # python tools/freeze_jss_phase4.py
} else {
    Invoke-PhaseFourPython tools/freeze_jss_phase4.py --verify
    Invoke-PhaseFourPython -m pytest tests/test_jss_phase4.py tests/test_jss_phase3.py -q
    Invoke-PhaseFourPython -m pytest
    Invoke-PhaseFourPython -m ruff check
    Invoke-PhaseFourPython -m mypy src tests tools
}
