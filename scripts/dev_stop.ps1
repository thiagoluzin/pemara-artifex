[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'dev_session.ps1')

$lock = Open-ArtifexDevLock
try {
    $stopped = 0
    foreach ($entry in Get-ArtifexDevSession) {
        $process = Get-ArtifexDevProcess $entry
        if ($process -and -not $process.HasExited) {
            Stop-Process -InputObject $process
            Wait-Process -InputObject $process -Timeout 5
            $stopped++
        }
    }
    if (Test-Path -LiteralPath $artifexSessionFile) {
        Remove-Item -LiteralPath $artifexSessionFile
    }
    Write-Output "Processos da sessão ARTIFEX encerrados: $stopped"
} finally {
    $lock.Dispose()
}
