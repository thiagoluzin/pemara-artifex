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
foreach ($port in 8188, 8000, 5173) {
    $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    if ($listeners) {
        $listeners | Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table -AutoSize
    } else {
        Write-Host "[INFO] Porta $port sem listener."
    }
}
Write-Host 'Confirme a saúde e a versão do ComfyUI pelo MCP comfyui-local (server_info e system_stats).'
Write-Host ('[INFO] Windows de 64 bits: ' + [Environment]::Is64BitOperatingSystem)
