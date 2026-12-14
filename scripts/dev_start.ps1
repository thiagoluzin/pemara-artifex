[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$ApiPort = 8000,
    [ValidateRange(1024, 65535)][int]$WebPort = 5173,
    [ValidateRange(1024, 65535)][int]$ComfyVideoPort = 8197,
    [switch]$EnableCodex,
    [switch]$EnableCinema,
    [string]$BridgeToken,
    [string]$DataRoot,
    [string]$ComfyRoot,
    [string]$Drama3Source,
    [string]$Drama3Models,
    [string]$SeedVcAdapter,
    [string]$SeedVcCli,
    [string]$SeedVcModels,
    [string]$FoleyRoot,
    [string]$FoleyClip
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
                -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($bound) {
                if ($bound.OwningProcess -eq $process.Id) { return $null }
                $child = Get-CimInstance Win32_Process -Filter "ProcessId = $($bound.OwningProcess)"
                if ($child -and $child.ParentProcessId -eq $process.Id) {
                    return (Get-Process -Id $child.ProcessId -ErrorAction Stop)
                }
            }
            throw "A porta $port não pertence ao processo iniciado pelo ARTIFEX."
        }
        Start-Sleep -Milliseconds 150
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "O serviço ARTIFEX na porta $port não respondeu. Consulte os logs em storage/dev."
}

if ($ApiPort -eq $WebPort) { throw 'Use portas diferentes para a API e o frontend.' }
if ($ComfyVideoPort -in @(8188, $ApiPort, $WebPort)) { throw 'Use uma porta de vídeo dedicada ao ARTIFEX.' }
if ($EnableCinema -and (-not $ComfyRoot -or $ComfyVideoPort -eq 8196)) {
    throw 'Para iniciar Cinema, informe a raiz do ComfyUI do ARTIFEX e uma porta separada da instância de Imago.'
}
$lock = Open-ArtifexDevLock
$processes = @()
$previousApiPort = $env:ARTIFEX_API_PORT
$previousWebPort = $env:ARTIFEX_WEB_PORT
$previousCodexEnabled = $env:ARTIFEX_CODEX_ENABLED
$previousBridgeToken = $env:ARTIFEX_BRIDGE_TOKEN
$previousDataRoot = $env:ARTIFEX_DATA_ROOT
$previousComfyRoot = $env:ARTIFEX_COMFYUI_ROOT
$previousComfyVideoPort = $env:ARTIFEX_COMFYUI_VIDEO_PORT
$sonusPaths = @{
    ARTIFEX_DRAMA3_SOURCE = $Drama3Source
    ARTIFEX_DRAMA3_MODELS = $Drama3Models
    ARTIFEX_SEEDVC_ADAPTER = $SeedVcAdapter
    ARTIFEX_SEEDVC_CLI = $SeedVcCli
    ARTIFEX_SEEDVC_MODELS = $SeedVcModels
    ARTIFEX_FOLEY_ROOT = $FoleyRoot
    ARTIFEX_FOLEY_CLIP = $FoleyClip
}
$previousSonusPaths = @{}
try {
    foreach ($entry in Get-ArtifexDevSession) {
        if (Get-ArtifexDevProcess $entry) { throw 'Já existe uma sessão ARTIFEX. Use dev_stop.ps1 para encerrá-la.' }
    }
    Assert-PortFree $ApiPort
    Assert-PortFree $WebPort
    if ($EnableCinema) { Assert-PortFree $ComfyVideoPort }

    $webRoot = Join-Path $artifexRoot 'apps/web'
    if (-not (Test-Path -LiteralPath (Join-Path $webRoot 'node_modules/vite/bin/vite.js'))) {
        throw 'As dependências do frontend ainda não estão disponíveis em apps/web/node_modules.'
    }
    $python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
    $apiPython = Join-Path $artifexRoot 'storage/web/python/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $apiPython -PathType Leaf)) { $apiPython = $python }
    $node = (Get-Command node -CommandType Application | Select-Object -First 1).Source
    $env:ARTIFEX_API_PORT = "$ApiPort"
    $env:ARTIFEX_WEB_PORT = "$WebPort"
    $env:ARTIFEX_COMFYUI_VIDEO_PORT = "$ComfyVideoPort"
    if ($BridgeToken) {
        $env:ARTIFEX_BRIDGE_TOKEN = $BridgeToken
    } else {
        $tokenBytes = New-Object byte[] 32
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            $rng.GetBytes($tokenBytes)
        } finally {
            $rng.Dispose()
        }
        $env:ARTIFEX_BRIDGE_TOKEN = ([BitConverter]::ToString($tokenBytes) -replace '-', '')
    }
    if ($DataRoot) { $env:ARTIFEX_DATA_ROOT = [IO.Path]::GetFullPath($DataRoot) }
    foreach ($item in $sonusPaths.GetEnumerator()) {
        if ($item.Value) {
            $previousSonusPaths[$item.Key] = [Environment]::GetEnvironmentVariable($item.Key, 'Process')
            $localPath = (Resolve-Path -LiteralPath $item.Value).ProviderPath
            [Environment]::SetEnvironmentVariable($item.Key, $localPath, 'Process')
        }
    }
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

    $api = Start-Process -FilePath $apiPython -ArgumentList 'services/api/run_dev.py' `
        -WorkingDirectory $artifexRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'api.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'api.err.log') -PassThru -WindowStyle Hidden
    $processes += $api

    $web = Start-Process -FilePath $node -ArgumentList 'node_modules/vite/bin/vite.js' `
        -WorkingDirectory $webRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'web.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'web.err.log') -PassThru -WindowStyle Hidden
    $processes += $web

    $apiChild = Wait-ArtifexHealth $api $ApiPort
    if ($apiChild) { $processes += $apiChild }
    $webChild = Wait-ArtifexHealth $web $WebPort
    if ($webChild) { $processes += $webChild }
    $exports = Start-Process -FilePath $python -ArgumentList 'services/worker/run_timeline.py' `
        -WorkingDirectory $artifexRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'exports.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'exports.err.log') -PassThru -WindowStyle Hidden
    $processes += $exports
    if ($EnableCinema) {
        $cinemaPython = Join-Path $artifexComfyPath 'venv/Scripts/python.exe'
        $h3Deps = Join-Path $artifexComfyPath 'h3_video_deps'
        $packs = @('artifex_kj_h3_sage', 'artifex_h3_sage_guard', 'ComfyUI-Spectrum-MiniMax-H3')
        if (-not (Test-Path -LiteralPath $cinemaPython -PathType Leaf) -or -not (Test-Path -LiteralPath $h3Deps -PathType Container)) {
            throw 'O runtime dedicado de Cinema precisa das dependências H3 já qualificadas.'
        }
        foreach ($pack in $packs) {
            if (-not (Test-Path -LiteralPath (Join-Path $artifexComfyPath "custom_nodes/$pack") -PathType Container)) {
                throw "O perfil de vídeo do ARTIFEX precisa do nó $pack."
            }
        }
        $cinemaCache = Join-Path $artifexComfyPath 'state/cache/cinema'
        $cinemaEnvironment = @{ PYTHONPATH = $h3Deps; PYTHONUTF8 = '1'; HF_HUB_OFFLINE = '1'; TRANSFORMERS_OFFLINE = '1' }
        foreach ($item in @{ TRITON_CACHE_DIR = 'triton'; TORCHINDUCTOR_CACHE_DIR = 'torchinductor'; CUDA_CACHE_PATH = 'cuda' }.GetEnumerator()) {
            $cacheDir = Join-Path $cinemaCache $item.Value
            New-Item -ItemType Directory -Path $cacheDir -Force | Out-Null
            $cinemaEnvironment[$item.Key] = $cacheDir
        }
        $argsCinema = @('main.py', '--listen', '127.0.0.1', '--port', "$ComfyVideoPort", '--base-directory', "`"$artifexComfyPath`"",
            '--offline', '--disable-auto-launch', '--disable-all-custom-nodes', '--disable-dynamic-vram', '--disable-async-offload',
            '--disable-cuda-graphs', '--reserve-vram', '4', '--whitelist-custom-nodes') + $packs
        $previousCinemaEnv = @{}
        foreach ($item in $cinemaEnvironment.GetEnumerator()) {
            $previousCinemaEnv[$item.Key] = [Environment]::GetEnvironmentVariable($item.Key, 'Process')
            [Environment]::SetEnvironmentVariable($item.Key, $item.Value, 'Process')
        }
        try {
            $cinema = Start-Process -FilePath $cinemaPython -ArgumentList $argsCinema `
                -WorkingDirectory (Join-Path $artifexComfyPath 'engine') -RedirectStandardOutput (Join-Path $artifexSessionDir 'cinema.log') `
                -RedirectStandardError (Join-Path $artifexSessionDir 'cinema.err.log') -PassThru -WindowStyle Hidden
        } finally {
            foreach ($item in $previousCinemaEnv.GetEnumerator()) {
                [Environment]::SetEnvironmentVariable($item.Key, $item.Value, 'Process')
            }
        }
        $processes += $cinema
        # A cold Cinema start can take over 30 s while loading CUDA and custom nodes.
        $deadline = [DateTime]::UtcNow.AddSeconds(120)
        do {
            $cinema.Refresh()
            if ($cinema.HasExited) { throw 'O ComfyUI de Cinema encerrou ao iniciar. Consulte storage/dev/cinema.err.log.' }
            $listener = Get-NetTCPConnection -LocalPort $ComfyVideoPort -LocalAddress '127.0.0.1' -State Listen -ErrorAction SilentlyContinue
            if ($listener) { break }
            Start-Sleep -Milliseconds 200
        } while ([DateTime]::UtcNow -lt $deadline)
        if (-not $listener) { throw 'O ComfyUI de Cinema ainda não abriu a porta dedicada.' }
        if ($listener.OwningProcess -ne $cinema.Id) {
            $child = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
            if ($child.ParentProcessId -ne $cinema.Id) { throw 'A porta do Cinema pertence a outro processo.' }
            $processes += Get-Process -Id $child.ProcessId -ErrorAction Stop
        }
    }
    $worker = Start-Process -FilePath $python -ArgumentList 'services/worker/run_generation.py' `
        -WorkingDirectory $artifexRoot -RedirectStandardOutput (Join-Path $artifexSessionDir 'worker.log') `
        -RedirectStandardError (Join-Path $artifexSessionDir 'worker.err.log') -PassThru -WindowStyle Hidden
    $processes += $worker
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
    $env:ARTIFEX_COMFYUI_VIDEO_PORT = $previousComfyVideoPort
    foreach ($item in $previousSonusPaths.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable($item.Key, $item.Value, 'Process')
    }
    $lock.Dispose()
}
