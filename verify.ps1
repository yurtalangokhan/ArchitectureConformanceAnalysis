param(
    [switch]$Replay,
    [string]$Subjects = (Join-Path $PSScriptRoot 'ArchitectureDrift\subjects')
)

$ErrorActionPreference = 'Stop'
if ($Replay) {
    $Subjects = (Resolve-Path -LiteralPath $Subjects).Path
}

function Invoke-ProjectPython {
    & .\.venv\Scripts\python.exe @args
    if ($LASTEXITCODE -ne 0) {
        throw "Python failed in $PWD with exit code $LASTEXITCODE"
    }
}

foreach ($project in 'ArchitectureDrift', 'IndependentDescriptorChecker') {
    Push-Location -LiteralPath (Join-Path $PSScriptRoot $project)
    try {
        Write-Host "Checking $project"
        $other = if ($project -eq 'ArchitectureDrift') { 'iedc' } else { 'archdrift' }
        Invoke-ProjectPython -c "import importlib.util, sys; sys.exit('$other must be isolated' if importlib.util.find_spec('$other') else 0)"
        Invoke-ProjectPython -m pytest
        Invoke-ProjectPython -m ruff check
        Invoke-ProjectPython -m mypy src tests tools
        if ($project -eq 'IndependentDescriptorChecker') {
            Invoke-ProjectPython -m iedc.cli verify
        }
    } finally {
        Pop-Location
    }
}

if ($Replay) {
    Push-Location -LiteralPath (Join-Path $PSScriptRoot 'IndependentDescriptorChecker')
    try {
        $archive = Join-Path $PSScriptRoot 'ArchitectureDrift'
        $ecac = Join-Path $archive 'results\study\completeness-v1\intent-aware-decisions.csv'
        $out = 'results\local-replay'
        Invoke-ProjectPython -m iedc.cli prepare --archive $archive
        Invoke-ProjectPython -m iedc.cli validate --archive $archive --subjects $Subjects
        Invoke-ProjectPython tools\verify_pins.py --archive $archive --subjects $Subjects
        Invoke-ProjectPython -m iedc.cli run --archive $archive --subjects $Subjects --out $out
        Invoke-ProjectPython -m iedc.cli verify --out $out
        Invoke-ProjectPython -m iedc.cli compare --archive $archive --ecac $ecac --out $out

        # Git provenance changes after import. Decisions and comparison tables must match.
        $files = @(
            'independent-verdicts.jsonl', 'independent-summary.json', 'exclusions.csv',
            'comparison\paired-verdicts.csv', 'comparison\agreement-matrix.csv',
            'comparison\disagreements.csv', 'comparison\unmatched-assessments.csv',
            'comparison\comparison-summary.md'
        )
        foreach ($file in $files) {
            $expected = Get-FileHash -LiteralPath (Join-Path 'results\study-v1' $file)
            $actual = Get-FileHash -LiteralPath (Join-Path $out $file)
            if ($expected.Hash -ne $actual.Hash) { throw "Replay differs in $file" }
        }
        Write-Host 'Replay matched the frozen decisions and comparison tables.'
    } finally {
        Pop-Location
    }
}
