[CmdletBinding()]
param(
    [string] $Branch = 'main',
    [string] $ServiceName
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$pythonPath = Join-Path $repositoryRoot '.venv\Scripts\python.exe'
$managePath = Join-Path $repositoryRoot 'manage.py'
$envPath = Join-Path $repositoryRoot '.env'

function Invoke-CheckedCommand {
    param(
        [Parameter(Mandatory = $true)][string] $FilePath,
        [Parameter(Mandatory = $true)][string[]] $Arguments
    )

    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "La commande a echoue ($LASTEXITCODE) : $FilePath"
    }
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git est requis sur le serveur Windows.'
}
if (-not (Test-Path -LiteralPath (Join-Path $repositoryRoot '.git'))) {
    throw 'Ce script doit etre lance depuis un clone Git existant du depot OREPA-Archives.'
}

$origin = & git -C $repositoryRoot remote get-url origin
if ($LASTEXITCODE -ne 0 -or $origin -notmatch 'github\.com[:/]adminorepaarchives-cell/orepa-archives(\.git)?$') {
    throw 'Le dépôt origin ne correspond pas au dépôt GitHub OREPA-Archives attendu.'
}

$currentBranch = & git -C $repositoryRoot branch --show-current
if ($LASTEXITCODE -ne 0 -or $currentBranch -ne $Branch) {
    throw "Le clone doit être sur la branche '$Branch' avant le déploiement."
}

$workingChanges = & git -C $repositoryRoot status --porcelain
if ($LASTEXITCODE -ne 0) {
    throw "Impossible de verifier l'etat du depot Git."
}
if ($workingChanges) {
    throw "Le clone contient des changements locaux. Sauvegardez-les ou nettoyez-les avant de deployer; aucun fichier n'a ete ecrase."
}

Invoke-CheckedCommand -FilePath 'git' -Arguments @('-C', $repositoryRoot, 'fetch', '--prune', 'origin', $Branch)
Invoke-CheckedCommand -FilePath 'git' -Arguments @('-C', $repositoryRoot, 'pull', '--ff-only', 'origin', $Branch)

if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $repositoryRoot '.env.example') -Destination $envPath
    throw "Un .env a ete cree depuis le modele. Completez ses secrets et parametres reels, puis relancez le deploiement."
}

& git -C $repositoryRoot check-ignore -q '.env'
if ($LASTEXITCODE -ne 0) {
    throw '.env doit etre ignore par Git afin que les secrets ne soient pas publies.'
}

if (-not (Test-Path -LiteralPath $pythonPath)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Invoke-CheckedCommand -FilePath 'py' -Arguments @('-3.12', '-m', 'venv', (Join-Path $repositoryRoot '.venv'))
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        Invoke-CheckedCommand -FilePath 'python' -Arguments @('-m', 'venv', (Join-Path $repositoryRoot '.venv'))
    } else {
        throw 'Installez Python 3 (64 bits) sur le serveur avant le deploiement.'
    }
}

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw "La creation de .venv a echoue."
}

$pythonVersion = & $pythonPath -c "import sys; print('{}.{}'.format(sys.version_info.major, sys.version_info.minor))"
if ($LASTEXITCODE -ne 0 -or $pythonVersion.Trim() -ne '3.12') {
    throw "Le deploiement exige Python 3.12; version de .venv detectee: $pythonVersion"
}

Push-Location $repositoryRoot
try {
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @('-m', 'pip', 'install', '--upgrade', 'pip')
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @('-m', 'pip', 'install', '-r', 'requirements.txt')
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @($managePath, 'check', '--deploy')
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @($managePath, 'migrate', '--noinput')
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @($managePath, 'seed_bureaux')
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @($managePath, 'ensure_admin')
    $envContent = [System.IO.File]::ReadAllText($envPath)
    $envContent = [regex]::Replace($envContent, '(?m)^OREPA_ADMIN_PASSWORD=.*(?:\r?\n|$)', '')
    $utf8 = New-Object System.Text.UTF8Encoding
    [System.IO.File]::WriteAllText($envPath, $envContent, $utf8)
    Invoke-CheckedCommand -FilePath $pythonPath -Arguments @($managePath, 'collectstatic', '--noinput')
} finally {
    Pop-Location
}

if ($ServiceName) {
    $service = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if (-not $service) {
        throw "Le service Windows '$ServiceName' n'existe pas. Configurez Waitress comme service avec le service informatique."
    }
    if ($service.Status -eq 'Running') {
        Restart-Service -Name $ServiceName
    } else {
        Start-Service -Name $ServiceName
    }
}

$revision = & git -C $repositoryRoot rev-parse --short HEAD
Write-Output "Deploiement termine (revision $revision)."
if (-not $ServiceName) {
    Write-Output "Aucun service n'a ete redemarre. Configurez ou redemarrez le service Waitress separement."
}
