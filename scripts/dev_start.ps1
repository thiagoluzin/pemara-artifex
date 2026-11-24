[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$ApiPort = 8000,
    [ValidateRange(1024, 65535)][int]$WebPort = 5173,
    [switch]$EnableCodex,
    [string]$DataRoot,
    [string]$ComfyRoot
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'dev_session.ps1')

function Assert-PortFree([int]$port) {
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
    $listener.ExclusiveAddressUse = $true
    try {
        $listener.Start()
    } catch [Net.Sockets.SocketException] {
        throw "Porta $port indisponível. Selecione outra porta ao iniciar o ARTIFEX."
    } finally {
        $listener.Stop()
    }
}

function Wait-ArtifexHealth($process, [int]$port) {
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    do {
        if ($process.HasExited) { throw "O serviço ARTIFEX na porta $port encerrou ao iniciar." }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$port/v1/health" -TimeoutSec 1 -MaximumRedirection 0
        } catch {
            $health = $null
        }
        if ($health.status -eq 'ok' -and $health.service -eq 'artifex-api') {
            $bound = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $port `
                -OwningProcess $process.Id -State Listen -ErrorAction SilentlyContinue
            if ($bound) { return }
            throw "A porta $port não pertence ao processo iniciado pelo ARTIFEX."
        }
        Start-Sleep -Milliseconds 150
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "O serviço ARTIFEX na porta $port não respondeu. Consulte os logs em storage/dev."
}

if ($ApiPort -eq $WebPort) { throw 'Use portas diferentes para a API e o frontend.' }
$lock = Open-ArtifexDevLock
$processes = @()
$previousApiPort = $env:ARTIFEX_API_PORT
$previousWebPort = $env:ARTIFEX_WEB_PORT
$previousCodexEnabled = $env:ARTIFEX_CODEX_ENABLED
$previousBridgeToken = $env:ARTIFEX_BRIDGE_TOKEN
$previousDataRoot = $env:ARTIFEX_DATA_ROOT
$previousComfyRoot = $env:ARTIFEX_COMFYUI_ROOT
try {
    foreach ($entry in Get-ArtifexDevSession) {
        if (Get-ArtifexDevProcess $entry) { throw 'Já existe uma sessão ARTIFEX. Use dev_stop.ps1 para encerrá-la.' }
    }
    Assert-PortFree $ApiPort
    Assert-PortFree $WebPort

    $webRoot = Join-Path $artifexRoot 'apps/web'
    if (-not (Test-Path -LiteralPath (Join-Path $webRoot 'node_modules/vite/bin/vite.js'))) {
        throw 'As dependências do frontend ainda não estão disponíveis em apps/web/node_modules.'
    }
    $python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
    $node = (Get-Command node -CommandType Application | Select-Object -First 1).Source
    $env:ARTIFEX_API_PORT = "$ApiPort"
    $env:ARTIFEX_WEB_PORT = "$WebPort"
    $env:ARTIFEX_BRIDGE_TOKEN = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    if ($DataRoot) { $env:ARTIFEX_DATA_ROOT = [IO.Path]::GetFullPath($DataRoot) }
    if ($ComfyRoot) {
        $artifexComfyPath = [IO.Path]::GetFullPath($ComfyRoot)
        if (-not (Test-Path -LiteralPath (Join-Path $artifexComfyPath 'engine/main.py') -PathType Leaf)) {
            throw 'A raiz ComfyUI dedicada do ARTIFEX não foi encontrada.'
        }
        $env:ARTIFEX_COMFYUI_ROOT = $artifexComfyPath
    }
    if ($EnableCodex) {
        $env:ARTIFEX_CODEX_ENABLED = '1'
    } else {
        $env:ARTIFEX_CODEX_ENABLED = '0'
    }

    $api = Start-Process -FilePath $python -ArgumentList 'services/api/run_dev.py' `
        -WorkingDirectory $artifexRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'api.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'api.err.log') -PassThru -WindowStyle Hidden
    $processes += $api

    $web = Start-Process -FilePath $node -ArgumentList 'node_modules/vite/bin/vite.js' `
        -WorkingDirectory $webRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'web.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'web.err.log') -PassThru -WindowStyle Hidden
    $processes += $web

    Wait-ArtifexHealth $api $ApiPort
    Wait-ArtifexHealth $web $WebPort
    $exports = Start-Process -FilePath $python -ArgumentList 'services/worker/run_timeline.py' `
        -WorkingDirectory $artifexRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'exports.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'exports.err.log') -PassThru -WindowStyle Hidden
    $processes += $exports
    if ($env:ARTIFEX_COMFYUI_ROOT) {
        $worker = Start-Process -FilePath $python -ArgumentList 'services/worker/run_generation.py' `
            -WorkingDirectory $artifexRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'worker.log') `
            -RedirectStandardError (Join-Path $artifexSessionDir 'worker.err.log') -PassThru -WindowStyle Hidden
        $processes += $worker
    }
    $entries = foreach ($process in $processes) {
        @{ id = $process.Id; startedAt = $process.StartTime.ToFileTimeUtc().ToString() }
    }
    @{ processes = @($entries) } | ConvertTo-Json | Set-Content -LiteralPath $artifexSessionFile -Encoding UTF8
    Write-Output "ARTIFEX pronto em http://127.0.0.1:$WebPort"
    Write-Output "API em http://127.0.0.1:$ApiPort/v1/health"
} catch {
    foreach ($process in $processes) {
        if (-not $process.HasExited) { Stop-Process -InputObject $process -ErrorAction Continue }
    }
    throw
} finally {
    $env:ARTIFEX_API_PORT = $previousApiPort
    $env:ARTIFEX_WEB_PORT = $previousWebPort
    $env:ARTIFEX_CODEX_ENABLED = $previousCodexEnabled
    $env:ARTIFEX_BRIDGE_TOKEN = $previousBridgeToken
    $env:ARTIFEX_DATA_ROOT = $previousDataRoot
    $env:ARTIFEX_COMFYUI_ROOT = $previousComfyRoot
    $lock.Dispose()
}
