$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = (Resolve-Path (Join-Path $scriptDir '..')).Path
$taskName = 'OREPA-Daily-Maintenance'
$batchFile = Join-Path $scriptDir 'daily_maintenance.bat'

if (-not (Test-Path $batchFile)) {
    throw "Script de maintenance introuvable: $batchFile"
}

$taskExists = schtasks /Query /TN "$taskName" 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "La tâche '$taskName' existe déjà. Suppression avant recréation..."
    schtasks /Delete /TN "$taskName" /F | Out-Null
}

$quotedBatch = '"' + $batchFile + '"'
schtasks /Create /TN "$taskName" /TR "cmd /c $quotedBatch" /SC DAILY /ST 02:00 /F

Write-Host "Tâche Windows planifiée créée: $taskName"
Write-Host "Chemin du script: $batchFile"
Write-Host "Heure: 02:00 chaque jour"
