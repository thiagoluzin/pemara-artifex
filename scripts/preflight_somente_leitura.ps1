[CmdletBinding()]
param()
$ErrorActionPreference = 'Continue'
$commands = @('git','node','npm','python','py','rustc','cargo','ffmpeg','ffprobe','nvidia-smi')
Write-Host '=== ARTIFEX: preflight SOMENTE LEITURA ==='
foreach ($name in $commands) {
    $tool = Get-Command $name -ErrorAction SilentlyContinue
    if ($tool) { Write-Host ('[OK] ' + $name + ' => ' + $tool.Source) }
    else { Write-Host ('[AUSENTE] ' + $name) }
}
try {
    $stats = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8188/system_stats' -TimeoutSec 2
    Write-Host '[INFO] ComfyUI respondeu no loopback (isso NÃO certifica compatibilidade dos modelos).'
} catch {
    Write-Host '[INFO] ComfyUI não respondeu em 8188; sem iniciar nem encerrar processos.'
}
Write-Host ('[INFO] Arquitetura: ' + [Environment]::Is64BitOperatingSystem)
Write-Host '[INFO] Nenhum arquivo/serviço foi modificado.'
