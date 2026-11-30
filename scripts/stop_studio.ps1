[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

& (Join-Path $PSScriptRoot 'dev_stop.ps1')

function Stop-OwnedSessionRecord($record) {
    if ($null -eq $record) { return $true }
    $proc = Get-Process -Id ([int]$record.id) -ErrorAction SilentlyContinue
    if (-not $proc) { return $true }
    if ($proc.StartTime.ToFileTimeUtc().ToString() -ne "$($record.startedAt)") {
        Write-Warning "PID $($record.id) não corresponde à sessão registrada; ignorado."
        return $false
    }
    Stop-Process -Id $proc.Id -Force -ErrorAction Stop
    $proc.WaitForExit(5000) | Out-Null
    return $true
}

$webSessionPath = Join-Path $root 'storage/web/session.json'
if (Test-Path -LiteralPath $webSessionPath) {
    $web = Get-Content -LiteralPath $webSessionPath -Raw | ConvertFrom-Json
    $closedAll = $true
    foreach ($entry in @($web.gateway, $web.tunnel)) {
        if (-not (Stop-OwnedSessionRecord $entry)) { $closedAll = $false }
    }
    if ($closedAll) {
        Remove-Item -LiteralPath $webSessionPath -Force -ErrorAction SilentlyContinue
        Write-Output 'Sessão web do ARTIFEX encerrada.'
    }
}

$imagoSessionPath = Join-Path $root 'storage/dev/imago_session.json'
if (Test-Path -LiteralPath $imagoSessionPath) {
    $imago = Get-Content -LiteralPath $imagoSessionPath -Raw | ConvertFrom-Json
    if (Stop-OwnedSessionRecord $imago) {
        Remove-Item -LiteralPath $imagoSessionPath -Force -ErrorAction SilentlyContinue
        Write-Output 'Sessão ComfyUI Imago do ARTIFEX encerrada.'
    }
}
