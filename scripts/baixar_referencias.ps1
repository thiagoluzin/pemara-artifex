# Uso: powershell -ExecutionPolicy Bypass -File .\scripts\baixar_referencias.ps1
# Padrão: IV Studio, OpenField e InvokeAI (este último pode ser grande).
# Para baixar apenas um: .\scripts\baixar_referencias.ps1 -Projects openfield
# Para baixar todas as 6 referências: .\scripts\baixar_referencias.ps1 -IncludeAll
[CmdletBinding()]
param(
    [string[]] $Projects = @('iv-studio','openfield','invokeai'),
    [switch] $IncludeAll
)
$ErrorActionPreference = 'Stop'
# Evita download automático de pesos LFS durante o checkout de referências.
$env:GIT_LFS_SKIP_SMUDGE = '1'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestPath = Join-Path $projectRoot 'references\open_source_lock.json'
$manifest = Get-Content -LiteralPath $manifestPath -Encoding UTF8 -Raw | ConvertFrom-Json
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git não encontrado. Instale-o manualmente antes de baixar referências.' }
$target = Join-Path $projectRoot '_references'
New-Item -Path $target -ItemType Directory -Force | Out-Null
$selected = @($manifest.projects | Where-Object { $IncludeAll -or ($Projects -contains $_.id) })
if ($selected.Count -eq 0) { throw ('Nenhum ID corresponde a: ' + ($Projects -join ', ')) }
foreach ($repo in $selected) {
    $dest = Join-Path $target $repo.id
    if (Test-Path -LiteralPath $dest) {
        Write-Host "Pasta já existe: $dest. Nenhuma alteração será feita."
        continue
    }
    Write-Host ("Clonando referência: {0} @ {1}" -f $repo.repository, $repo.commit)
    # Download sob demanda de blobs; não executa código upstream nem instala dependências.
    & git -c core.hooksPath=NUL clone --no-checkout --filter=blob:none --single-branch --branch $repo.branch -- $repo.url $dest
    if ($LASTEXITCODE -ne 0) { throw "Falha no clone de $($repo.id)" }
    & git -C $dest -c core.hooksPath=NUL checkout --detach $repo.commit
    if ($LASTEXITCODE -ne 0) { throw "Não foi possível obter o commit fixado $($repo.commit) de $($repo.id). Não cair para HEAD." }
    $sha = (& git -C $dest rev-parse HEAD).Trim()
    if ($sha -ne $repo.commit) { throw "SHA incorreto em $($repo.id): $sha" }
    Write-Host "Fonte fixa pronta para ESTUDO: $($repo.id) ($sha). Conferir LICENSE/THIRD_PARTY_NOTICES."
}
Write-Host 'Concluído. Não execute instalações desses repositórios sobre o runtime do Maestro.'
