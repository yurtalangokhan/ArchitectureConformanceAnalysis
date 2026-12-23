# Run from the repository root. The default action is offline verification.
param([switch]$Acquire)

$ErrorActionPreference = 'Stop'
$env:Path = "$PWD\.venv\Scripts;$PWD\workspaces\tools\aspire;$env:Path"
$env:PYTHONUTF8 = '1'
$env:SEMGREP_SEND_METRICS = 'off'
$env:SEMGREP_ENABLE_VERSION_CHECK = '0'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'

function Invoke-AcquisitionPython {
    python @args
    if ($LASTEXITCODE -ne 0) { throw "Exit $LASTEXITCODE from python $args" }
}

if ($Acquire) {
    if (Test-Path -LiteralPath 'results/study/acquisition-v1/hashes.json') {
        throw 'Acquisition is frozen. Use the default offline verification.'
    }
    Invoke-AcquisitionPython -c "from pathlib import Path; from archdrift.experiments.acquisition import verify_inputs; print(len(verify_inputs(Path.cwd())))"
    foreach ($id in 'TS-M06','TS-M07','TS-M08','TS-M09','TS-M10',
                    'ES-M06','ES-M07','ES-M08','ES-M09','ES-M10','ES-M11',
                    'AS-M07','AS-M08','AS-M09','AS-M10','AS-M11') {
        $system = @{'AS'='astronomy-shop';'ES'='eshop';'TS'='teastore'}[$id.Substring(0,2)]
        if (!(Test-Path -LiteralPath "workspaces/records/$system/$id.json")) {
            Invoke-AcquisitionPython tools/prepare_mutant.py --mutation $id
        }
    }
    Invoke-AcquisitionPython tools/acquire_declarations.py
    foreach ($profile in 'tea','tea-extra','shop','core','proxy','full') {
        python tools/execute_capture.py $profile
        if ($LASTEXITCODE -ne 0) { Write-Warning "Review the operational log for $profile" }
    }
    Invoke-AcquisitionPython tools/freeze_acquisition.py --progress
    # After recording all diagnosed exclusions and finishing any permitted retries
    # python tools/freeze_acquisition.py
} else {
    Invoke-AcquisitionPython tools/freeze_acquisition.py --verify
    Invoke-AcquisitionPython -m pytest tests/test_acquisition.py tests/test_ablations.py -q
    Invoke-AcquisitionPython -m pytest
    Invoke-AcquisitionPython -m ruff check
    Invoke-AcquisitionPython -m mypy src tests tools
}
