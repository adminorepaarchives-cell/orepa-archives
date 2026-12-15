param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $DjangoArgs
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$managePath = Join-Path $projectRoot 'manage.py'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw "Python de l'environnement virtuel introuvable : $pythonPath"
}
if (-not (Test-Path -LiteralPath $managePath)) {
    throw "manage.py introuvable : $managePath"
}
if (-not $DjangoArgs -or $DjangoArgs.Count -eq 0) {
    throw 'Utilisation : .\scripts\run_manage.ps1 migrate'
}

Push-Location $projectRoot
try {
    & $pythonPath $managePath @DjangoArgs
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
