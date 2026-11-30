[CmdletBinding()]
param(
    [string]$TaskName = 'Pemara ARTIFEX Web',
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
    [switch]$PrintOnly
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$studioScript = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'start_studio.ps1') -ErrorAction Stop).Path

function Resolve-StablePowerShell {
    $candidates = @()
    $pwsh = Get-Command pwsh.exe -ErrorAction SilentlyContinue
    if ($pwsh) { $candidates += $pwsh.Source }
    $standardPwsh = Join-Path $env:ProgramFiles 'PowerShell/7/pwsh.exe'
    if (Test-Path -LiteralPath $standardPwsh -PathType Leaf) { $candidates += $standardPwsh }
    foreach ($candidate in $candidates) {
        if ($candidate -notlike '*WindowsApps\OpenAI.CodexPrimaryRuntime*') {
            return $candidate
        }
    }
    $winPs = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    if (Test-Path -LiteralPath $winPs -PathType Leaf) { return $winPs }
    throw 'Executável PowerShell estável não encontrado.'
}

function Quote-Arg([string]$value) {
    return '"' + ($value -replace '"', '\"') + '"'
}

$executable = Resolve-StablePowerShell
$argList = @(
    '-NoProfile',
    '-ExecutionPolicy', 'Bypass',
    '-WindowStyle', 'Hidden',
    '-File', (Quote-Arg $studioScript)
)

$stringParams = [ordered]@{
    DataRoot = $DataRoot
    ComfyRoot = $ComfyRoot
    Drama3Source = $Drama3Source
    Drama3Models = $Drama3Models
    SeedVcAdapter = $SeedVcAdapter
    SeedVcCli = $SeedVcCli
    SeedVcModels = $SeedVcModels
    FoleyRoot = $FoleyRoot
    FoleyClip = $FoleyClip
    TunnelConfig = $TunnelConfig
}
foreach ($entry in $stringParams.GetEnumerator()) {
    if ($entry.Value) {
        $argList += "-$($entry.Key)"
        $argList += (Quote-Arg $entry.Value)
    }
}
if ($SessionCacheTtl -gt 0) {
    $argList += '-SessionCacheTtl'
    $argList += $SessionCacheTtl.ToString([Globalization.CultureInfo]::InvariantCulture)
}

$argumentLine = $argList -join ' '

if ($PrintOnly) {
    Write-Output "TaskName: $TaskName"
    Write-Output "Execute: $executable"
    Write-Output "Arguments: $argumentLine"
    Write-Output "WorkingDirectory: $root"
    return
}

$userAccount = if ($env:USERDOMAIN) { "$env:USERDOMAIN\$env:USERNAME" } else { $env:USERNAME }
$action = New-ScheduledTaskAction -Execute $executable -Argument $argumentLine -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $userAccount
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) `
    -MultipleInstances IgnoreNew `
    -RestartCount 2 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $userAccount -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Description 'Inicia o estúdio ARTIFEX completo, gateway web com sessão Maestro e túnel Cloudflare.' `
    -Force | Out-Null

Write-Output "Tarefa '$TaskName' registrada para $userAccount usando $executable."
