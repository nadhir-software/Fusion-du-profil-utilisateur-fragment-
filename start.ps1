param()

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$frontendRoot = Join-Path $projectRoot "frontend"
$pythonUrl = "https://www.python.org/downloads/windows/"
$nodeUrl = "https://nodejs.org/en/download"

function Stop-WithRuntimeLinks {
    param([string]$Message)

    Write-Host "$Message`nPython 3.11/3.12 : $pythonUrl`nNode.js 18+ : $nodeUrl" -ForegroundColor Yellow
    Start-Process $pythonUrl
    Start-Process $nodeUrl
    exit 1
}

$pythonExe = Get-Command "py.exe" -ErrorAction SilentlyContinue
$pythonPrefix = @()
$pythonVersion = $null

if ($pythonExe) {
    foreach ($version in @("3.12", "3.11")) {
        $result = & $pythonExe.Source "-$version" --version 2>&1
        if ($LASTEXITCODE -eq 0 -and "$result" -match "Python $([regex]::Escape($version))\.") {
            $pythonPrefix = @("-$version")
            $pythonVersion = "$result"
            break
        }
    }
}

if (-not $pythonVersion) {
    $pythonExe = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if ($pythonExe) {
        $result = & $pythonExe.Source --version 2>&1
        if ($LASTEXITCODE -eq 0 -and "$result" -match "Python 3\.(11|12)\.") {
            $pythonVersion = "$result"
        }
    }
}

if (-not $pythonVersion) {
    Stop-WithRuntimeLinks "Python 3.11 ou 3.12 est requis."
}

$nodeExe = Get-Command "node.exe" -ErrorAction SilentlyContinue
$npmExe = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if (-not $nodeExe -or -not $npmExe) {
    Stop-WithRuntimeLinks "Node.js 18 ou supérieur et npm sont requis."
}

$nodeVersion = & $nodeExe.Source --version
if ($LASTEXITCODE -ne 0 -or $nodeVersion -notmatch "^v(\d+)\." -or [int]$Matches[1] -lt 18) {
    Stop-WithRuntimeLinks "Node.js 18 ou supérieur est requis."
}

Write-Host "Python détecté : $pythonVersion"
Write-Host "Node.js détecté : $nodeVersion"

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    & $pythonExe.Source @pythonPrefix -m venv (Join-Path $projectRoot ".venv")
    if ($LASTEXITCODE -ne 0) {
        throw "La création de l'environnement Python a échoué."
    }
}

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "La mise à jour de pip a échoué."
}

& $venvPython -m pip install -e ".[dev]"
if ($LASTEXITCODE -ne 0) {
    throw "L'installation des dépendances Python a échoué."
}

Push-Location $frontendRoot
try {
    & $npmExe.Source ci
    if ($LASTEXITCODE -ne 0) {
        throw "L'installation des dépendances du dashboard a échoué."
    }

    & $npmExe.Source run build
    if ($LASTEXITCODE -ne 0) {
        throw "La compilation du dashboard a échoué."
    }
}
finally {
    Pop-Location
}

$envFile = Join-Path $projectRoot ".env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $projectRoot ".env.example") $envFile
    Write-Host "Fichier .env créé depuis .env.example."
}

Start-Process -FilePath $venvPython `
    -ArgumentList @("-m", "uvicorn", "maha_these.layer5_api.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $projectRoot

Start-Process -FilePath $npmExe.Source `
    -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1") `
    -WorkingDirectory $frontendRoot

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173"

Write-Host "Application démarrée : http://127.0.0.1:5173"
Write-Host "API et documentation : http://127.0.0.1:8000/docs"
Write-Host "Les extras IA/crawling du pipeline réel sont optionnels : consultez README.md."
