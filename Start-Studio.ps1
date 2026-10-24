param(
    [switch]$Install,
    [switch]$StartOllama
)

$ErrorActionPreference = 'Stop'
$studioRoot = $PSScriptRoot
$frontendRoot = Join-Path $studioRoot 'frontend'

function Test-StudioService([string]$Uri) {
    try {
        $null = Invoke-RestMethod -Uri $Uri -TimeoutSec 2
        return $true
    } catch { return $false }
}

function Wait-StudioService([string]$Uri, [System.Diagnostics.Process]$Process, [string]$Name, [string]$LogPath) {
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        $Process.Refresh()
        if ($Process.HasExited) { throw "$Name exited during startup. See $LogPath" }
        if (Test-StudioService $Uri) { return }
        Start-Sleep -Milliseconds 300
    }
    throw "$Name did not become ready. See $LogPath"
}

if ($Install) {
    Push-Location $studioRoot
    try {
        python -m pip install -r requirements.txt -r requirements-web.txt
        if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
    } finally { Pop-Location }
    Push-Location $frontendRoot
    try {
        npm.cmd ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    } finally { Pop-Location }
}

if (!(Test-Path -LiteralPath (Join-Path $frontendRoot 'node_modules/next/package.json'))) {
    throw 'Frontend dependencies are missing. Run .\Start-Studio.ps1 -Install first.'
}

$busyPorts = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in @(3000, 8000) } |
    Select-Object -ExpandProperty LocalPort -Unique)
if ($busyPorts.Count -gt 0) {
    throw "Port(s) $($busyPorts -join ', ') are already in use. Stop the previous frontend/backend before starting Studio, so the latest code is loaded."
}

$logRoot = Join-Path $studioRoot 'logs'
$null = New-Item -ItemType Directory -Path $logRoot -Force
$launchId = Get-Date -Format 'yyyyMMdd-HHmmss'

if ($StartOllama) {
    if (!(Test-StudioService 'http://127.0.0.1:11434/api/tags')) {
        $ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
        if (!$ollamaCommand) { throw 'Ollama was not found. Install Ollama and reopen PowerShell, or start your configured model service separately.' }
        $ollamaErrorLog = Join-Path $logRoot "ollama-$launchId.err.log"
        $ollamaProcess = Start-Process -FilePath $ollamaCommand.Source -ArgumentList @('serve') -WorkingDirectory $studioRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logRoot "ollama-$launchId.log") -RedirectStandardError $ollamaErrorLog
        Wait-StudioService 'http://127.0.0.1:11434/api/tags' $ollamaProcess 'Ollama' $ollamaErrorLog
    }
    Write-Host 'Ollama is ready at http://127.0.0.1:11434 (left running when Studio closes).'
}

$apiProcess = $null
try {
    $apiErrorLog = Join-Path $logRoot "studio-api-$launchId.err.log"
    $apiProcess = Start-Process -FilePath (Get-Command python).Source -ArgumentList @('-m', 'uvicorn', 'src.web.app:app', '--host', '127.0.0.1', '--port', '8000') -WorkingDirectory $studioRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logRoot "studio-api-$launchId.log") -RedirectStandardError $apiErrorLog
    Wait-StudioService 'http://127.0.0.1:8000/api/health' $apiProcess 'FastAPI' $apiErrorLog
    Write-Host 'FastAPI is ready. Starting MetaQA Studio at http://127.0.0.1:3000/chat'
    Write-Host 'FastAPI docs: http://127.0.0.1:8000/docs'
    Write-Host "Backend logs: $apiErrorLog"
    Write-Host 'Press Ctrl+C to stop the frontend and backend.'
    Push-Location $frontendRoot
    try {
        npm.cmd start
        if ($LASTEXITCODE -ne 0) { throw 'The frontend exited with an error.' }
    } finally { Pop-Location }
} finally {
    if ($null -ne $apiProcess) {
        $apiProcess.Refresh()
        if (!$apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id }
    }
}
