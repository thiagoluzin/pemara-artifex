[CmdletBinding()]
param([string]$TunnelConfig)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$state = Join-Path $root 'storage/web'
$sessionFile = Join-Path $state 'session.json'
$entry = Join-Path $root 'services/api/artifex_web.py'
New-Item -ItemType Directory -Path $state -Force | Out-Null
$lock = [IO.File]::Open((Join-Path $state 'start.lock'), 'OpenOrCreate', 'ReadWrite', 'None')

function Get-OwnedProcess($record) {
    if ($null -eq $record) { return }
    $live = Get-Process -Id $record.id -ErrorAction SilentlyContinue
    if ($live -and $live.StartTime.ToFileTimeUtc().ToString() -eq $record.startedAt) { $live }
}

try {
    if (-not (Test-Path -LiteralPath (Join-Path $root 'apps/web/dist/index.html'))) {
        throw 'O bundle do ARTIFEX web precisa ser gerado.'
    }
    if ($TunnelConfig) { $TunnelConfig = (Resolve-Path -LiteralPath $TunnelConfig -ErrorAction Stop).Path }
    $session = if (Test-Path -LiteralPath $sessionFile) {
        Get-Content -LiteralPath $sessionFile -Raw | ConvertFrom-Json -AsHashtable
    } else { @{} }
    $gateway = Get-OwnedProcess $session.gateway
    if (-not $gateway) {
        if (Get-NetTCPConnection -State Listen -LocalPort 5190 -ErrorAction SilentlyContinue) {
            throw 'A porta 5190 já está em uso.'
        }
        $python = Join-Path $state 'python/Scripts/python.exe'
        if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { $python = (Get-Command python.exe).Source }
        $gateway = Start-Process -FilePath $python -ArgumentList @('-X', 'utf8', ('"' + $entry + '"')) -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $state 'gateway.stdout.log') -RedirectStandardError (Join-Path $state 'gateway.stderr.log')
        $session.gateway = @{id=$gateway.Id; startedAt=$gateway.StartTime.ToFileTimeUtc().ToString()}
        $session | ConvertTo-Json | Set-Content -LiteralPath $sessionFile -Encoding utf8
    }
    $ready = $false
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    do {
        if ($gateway.HasExited) { throw 'O gateway do ARTIFEX encerrou durante a abertura.' }
        try {
            $response = Invoke-WebRequest 'http://127.0.0.1:5190/v1/projects' -Headers @{Host='artifex.pemaratech.com.br';'X-Forwarded-Proto'='https'} -TimeoutSec 3 -SkipHttpErrorCheck
            $ready = $response.StatusCode -eq 401 -and
                ($response.Content | ConvertFrom-Json).error.code -eq 'MAESTRO_LOGIN_REQUIRED'
        } catch { $ready = $false }
        if (-not $ready) { Start-Sleep -Milliseconds 200 }
    } while (-not $ready -and [DateTime]::UtcNow -lt $deadline)
    if (-not $ready) { throw 'O gateway não confirmou a proteção de login.' }
    if ($TunnelConfig -and -not (Get-OwnedProcess $session.tunnel)) {
        $binary = (Get-Command cloudflared.exe).Source
        $tunnel = Start-Process -FilePath $binary -ArgumentList @('--config', ('"' + $TunnelConfig + '"'), 'tunnel', 'run') -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $state 'tunnel.stdout.log') -RedirectStandardError (Join-Path $state 'tunnel.stderr.log')
        $session.tunnel = @{id=$tunnel.Id; startedAt=$tunnel.StartTime.ToFileTimeUtc().ToString()}
        $session | ConvertTo-Json | Set-Content -LiteralPath $sessionFile -Encoding utf8
    }
    Write-Output 'ARTIFEX web com proteção Maestro em 127.0.0.1:5190.'
} finally {
    $lock.Dispose()
}
