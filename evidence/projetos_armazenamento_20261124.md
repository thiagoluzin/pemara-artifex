# Arquivar no G: e apagar projetos

Validado em 24/11/2026 na página **Projetos** do ARTIFEX. A sessão principal está na porta 5180 com a migração SQLite 7 aplicada. Apenas a API da sessão foi atualizada após a conferência da fila.

- O teste no Edge usou dados ativos no E: e o pacote de arquivo no G:. Conferiu a mídia original no ZIP, restaurou o mesmo projeto e comparou os bytes da prévia restaurada. Também confirmou a exclusão definitiva do pacote e o retorno 404 do projeto e da mídia.
- A jornada foi repetida na sessão principal, com um projeto sintético e a pasta `G:/Projetos_Arquivados/ARTIFEX`. A confirmação foi verificada a 390 px de largura. Os projetos que já estavam na sessão ficaram fora da operação.
- Os testes da API cobriram geração na fila, nome incorreto, pacote corrompido, disco indisponível, retomada após falha de remoção e preservação de outro projeto e de seus arquivos. Verificaram a limpeza de backup, registros, exportações e arquivos de runtime associados ao projeto.

`python -m pytest services/api/tests -q --tb=short` passou em 90 testes com `ARTIFEX_RUN_SONUS_UI=1`. O Edge passou em duas jornadas de projetos na sessão isolada e na jornada de arquivar, restaurar e apagar na sessão principal. Ruff, o build do frontend e o validador do blueprint passaram. O lint do frontend registrou dois avisos de Fast Refresh em componentes preexistentes.
