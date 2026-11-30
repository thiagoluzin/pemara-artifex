[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)][int]$ApiPort = 8016,
    [ValidateRange(1024, 65535)][int]$WebPort = 5178,
    [ValidateRange(1024, 65535)][int]$ComfyImagePort = 8196,
    [ValidateRange(1024, 65535)][int]$ComfyVideoPort = 8197,
    [string]$DataRoot = $env:ARTIFEX_DATA_ROOT,
    [string]$ComfyRoot = $env:ARTIFEX_COMFYUI_ROOT,
    [string]$Drama3Source = $env:ARTIFEX_DRAMA3_SOURCE,
    [string]$Drama3Models = $env:ARTIFEX_DRAMA3_MODELS,
    [string]$SeedVcAdapter = $env:ARTIFEX_SEEDVC_ADAPTER,
    [string]$SeedVcCli = $env:ARTIFEX_SEEDVC_CLI,
    [string]$SeedVcModels = $env:ARTIFEX_SEEDVC_MODELS,
    [string]$FoleyRoot = $env:ARTIFEX_FOLEY_ROOT,
    [string]$FoleyClip = $env:ARTIFEX_FOLEY_CLIP,
    [string]$TunnelConfig = $env:ARTIFEX_TUNNEL_CONFIG,
    [double]$SessionCacheTtl = 5,
    [switch]$SkipCodex,
    [switch]$SkipImago,
    [switch]$SkipCinema,
    [switch]$SkipWeb
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$devDir = Join-Path $root 'storage/dev'
New-Item -ItemType Directory -Path $devDir -Force | Out-Null

if ($ApiPort -eq $WebPort) { throw 'Use portas diferentes para API e frontend.' }
if ($ComfyImagePort -eq 8188 -or $ComfyVideoPort -eq 8188) {
    throw 'A porta 8188 é reservada ao Maestro. Use portas dedicadas ao ARTIFEX.'
}
if ($ComfyImagePort -eq $ComfyVideoPort) {
    throw 'As portas de Imago e Cinema devem ser distintas.'
}

function Test-ComfyReady([int]$port) {
    try {
        $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$port/system_stats" -TimeoutSec 2
        return $resp.StatusCode -eq 200
    } catch {
        return $false
    }
}

if (-not $SkipImago -and $ComfyRoot) {
    $resolvedComfy = [IO.Path]::GetFullPath($ComfyRoot)
    $comfyPy = Join-Path $resolvedComfy 'venv/Scripts/python.exe'
    $comfyEngine = Join-Path $resolvedComfy 'engine'
    $comfyMain = Join-Path $comfyEngine 'main.py'
    if (-not (Test-Path -LiteralPath $comfyPy -PathType Leaf) -or -not (Test-Path -LiteralPath $comfyMain -PathType Leaf)) {
        throw "Runtime ComfyUI dedicado não encontrado em $resolvedComfy."
    }
    if (-not (Test-ComfyReady $ComfyImagePort)) {
        if (Get-NetTCPConnection -State Listen -LocalAddress '127.0.0.1' -LocalPort $ComfyImagePort -ErrorAction SilentlyContinue) {
            throw "A porta $ComfyImagePort está ocupada e não respondeu como ComfyUI."
        }
        $envOverrides = @{
            PYTHONUTF8 = '1'
            HF_HUB_OFFLINE = '1'
            TRANSFORMERS_OFFLINE = '1'
        }
        $prevEnv = @{}
        foreach ($entry in $envOverrides.GetEnumerator()) {
            $prevEnv[$entry.Key] = [Environment]::GetEnvironmentVariable($entry.Key, 'Process')
            [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, 'Process')
        }
        try {
            $imagoArgs = @(
                'main.py', '--listen', '127.0.0.1', '--port', "$ComfyImagePort",
                '--base-directory', "`"$resolvedComfy`"", '--offline',
                '--disable-all-custom-nodes', '--disable-auto-launch', '--reserve-vram', '4'
            )
            $imago = Start-Process -FilePath $comfyPy -ArgumentList $imagoArgs `
                -WorkingDirectory $comfyEngine `
                -RedirectStandardOutput (Join-Path $devDir "imago_$ComfyImagePort.log") `
                -RedirectStandardError (Join-Path $devDir "imago_$ComfyImagePort.err.log") `
                -PassThru -WindowStyle Hidden
        } finally {
            foreach ($entry in $prevEnv.GetEnumerator()) {
                [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, 'Process')
            }
        }
        $deadline = [DateTime]::UtcNow.AddSeconds(90)
        $imagoReady = $false
        while ([DateTime]::UtcNow -lt $deadline) {
            if ($imago.HasExited) {
                throw "ComfyUI Imago ($ComfyImagePort) encerrou ao iniciar (código $($imago.ExitCode))."
            }
            if (Test-ComfyReady $ComfyImagePort) {
                $imagoReady = $true
                break
            }
            Start-Sleep -Milliseconds 500
        }
        if (-not $imagoReady) {
            if (-not $imago.HasExited) { Stop-Process -Id $imago.Id -Force -ErrorAction SilentlyContinue }
            throw "Tempo esgotado aguardando http://127.0.0.1:$ComfyImagePort/system_stats."
        }
        $imagoSessionFile = Join-Path $devDir 'imago_session.json'
        @{
            id = $imago.Id
            startedAt = $imago.StartTime.ToFileTimeUtc().ToString()
            port = $ComfyImagePort
        } | ConvertTo-Json | Set-Content -LiteralPath $imagoSessionFile -Encoding UTF8
        Write-Output "ComfyUI Imago pronto em http://127.0.0.1:$ComfyImagePort (PID $($imago.Id))"
    } else {
        Write-Output "ComfyUI Imago já ativo em http://127.0.0.1:$ComfyImagePort"
    }
}

$tokenBytes = New-Object byte[] 32
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $rng.GetBytes($tokenBytes)
} finally {
    $rng.Dispose()
}
$sharedToken = ([BitConverter]::ToString($tokenBytes) -replace '-', '')

$devArgs = @{
    ApiPort = $ApiPort
    WebPort = $WebPort
    ComfyVideoPort = $ComfyVideoPort
    BridgeToken = $sharedToken
}
if (-not $SkipCodex) { $devArgs['EnableCodex'] = $true }
if (-not $SkipCinema -and $ComfyRoot) { $devArgs['EnableCinema'] = $true }
if ($DataRoot) { $devArgs['DataRoot'] = $DataRoot }
if ($ComfyRoot) { $devArgs['ComfyRoot'] = $ComfyRoot }
if ($Drama3Source) { $devArgs['Drama3Source'] = $Drama3Source }
if ($Drama3Models) { $devArgs['Drama3Models'] = $Drama3Models }
if ($SeedVcAdapter) { $devArgs['SeedVcAdapter'] = $SeedVcAdapter }
if ($SeedVcCli) { $devArgs['SeedVcCli'] = $SeedVcCli }
if ($SeedVcModels) { $devArgs['SeedVcModels'] = $SeedVcModels }
if ($FoleyRoot) { $devArgs['FoleyRoot'] = $FoleyRoot }
if ($FoleyClip) { $devArgs['FoleyClip'] = $FoleyClip }

& (Join-Path $PSScriptRoot 'dev_start.ps1') @devArgs

if (-not $SkipWeb) {
    $webArgs = @{
        UpstreamUrl = "http://127.0.0.1:$ApiPort"
        BridgeOrigin = "http://127.0.0.1:$WebPort"
        BridgeToken = $sharedToken
        SessionCacheTtl = $SessionCacheTtl
    }
    if ($TunnelConfig) { $webArgs['TunnelConfig'] = $TunnelConfig }
    & (Join-Path $PSScriptRoot 'start_web.ps1') @webArgs
}

Write-Output "Estúdio ARTIFEX ativo:"
Write-Output "  Frontend: http://127.0.0.1:$WebPort/#inicio"
Write-Output "  API FastAPI: http://127.0.0.1:$ApiPort/v1/health"
if (-not $SkipWeb) {
    Write-Output "  Gateway web direto (:5190 -> :$ApiPort): http://127.0.0.1:5190/login"
}
