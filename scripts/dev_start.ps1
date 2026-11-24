# ARTIFEX — inicia API + frontend em modo de desenvolvimento.
# Não toca em Maestro, ComfyUI (8188) nem em processos desconhecidos.
# Porta API: 8000 (livre, verificado no preflight). Porta web: 5173 (livre).
# Logs em evidence/logs/.

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $root 'evidence\logs'
New-Item -ItemType Directory -Path $logs -Force | Out-Null

function Test-PortFree([int]$port) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    return -not $conn
}

Write-Host '=== ARTIFEX dev start ==='

# --- API ---
if (Test-PortFree 8000) {
    Write-Host '[INFO] Iniciando API em 127.0.0.1:8000 ...'
    $apiLog = Join-Path $logs 'api.log'
    $api = Start-Process -FilePath 'python' -ArgumentList '-m', 'uvicorn', 'app.main:app', '--app-dir', 'services/api', '--host', '127.0.0.1', '--port', '8000', '--reload' -WorkingDirectory $root -RedirectStandardOutput $apiLog -RedirectStandardError (Join-Path $logs 'api.err.log') -PassThru -WindowStyle Hidden
    Write-Host "[OK] API iniciada (PID $($api.Id)). Log: $apiLog"
} else {
    Write-Host '[INFO] Porta 8000 já em uso — API já rodando ou processo existente. Não vou encerrar.'
}

# --- Frontend ---
if (Test-PortFree 5173) {
    Write-Host '[INFO] Iniciando frontend em 127.0.0.1:5173 ...'
    $webLog = Join-Path $logs 'web.log'
    $web = Start-Process -FilePath 'npm.cmd' -ArgumentList '--prefix', 'apps/web', 'run', 'dev' -WorkingDirectory $root -RedirectStandardOutput $webLog -RedirectStandardError (Join-Path $logs 'web.err.log') -PassThru -WindowStyle Hidden
    Write-Host "[OK] Frontend iniciado (PID $($web.Id)). Log: $webLog"
} else {
    Write-Host '[INFO] Porta 5173 já em uso — frontend já rodando ou processo existente. Não vou encerrar.'
}

Write-Host ''
Write-Host 'Acesse: http://127.0.0.1:5173 (frontend) e http://127.0.0.1:8000/v1/health (API)'
Write-Host 'Para encerrar: scripts/dev_stop.ps1'

