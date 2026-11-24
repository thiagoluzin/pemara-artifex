# ARTIFEX — encerra API + frontend de desenvolvimento iniciados por dev_start.ps1.
# Só encerra processos que escutam nas portas 8000 e 5173 (não toca em Maestro/ComfyUI).

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

Write-Host '=== ARTIFEX dev stop ==='

foreach ($port in @(8000, 5173)) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if (-not $conn) {
        Write-Host "[INFO] Porta $port livre — nada a encerrar."
        continue
    }
    $procIds = $conn | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $procIds) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "[INFO] Encerrando PID $procId ($($proc.ProcessName)) na porta $port ..."
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Host "[OK] PID $procId encerrado."
        }
    }
}

Write-Host ''
Write-Host 'Pronto. Maestro/ComfyUI (8188) não foram tocados.'
