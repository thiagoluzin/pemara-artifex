# Fontes externas

`open_source_lock.json` fixa os SHAs consultados em 24/11/2026. `scripts/baixar_referencias.ps1` permite clonar em `_references/` (IGNORADO pelo Git). Isso **não instala nenhuma IA** e não copia código do upstream para o ARTIFEX. Por padrão, o script clona os três projetos principais (IV Studio, OpenField e InvokeAI). Para reduzir tempo/espaço, comece apenas por `-Projects iv-studio,openfield` e deixe InvokeAI para a fase de Canvas. Não tratar listagem de repositórios como autorização para copiar ativos/licenças de terceiros.

Observação: os commits fixados podem deixar de estar acessíveis caso os autores reescrevam histórico; nesse caso não trocar automaticamente para HEAD. Registre o incidente e submeta revisão da atualização.
