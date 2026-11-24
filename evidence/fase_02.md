# ARTIFEX — Fase 02 em 24/11/2026

## Entrega

- **Projetos** cria, abre, edita, arquiva e restaura projetos. A estrutura permite criar, renomear, reordenar e arquivar episódios, cenas e takes. A Home mostra os projetos reais recentes quando disponíveis.
- **Biblioteca** importa arquivos locais, filtra a mídia por projeto e tipo, e mostra miniatura, prévia e SHA-256. As capas DEMO existentes foram usadas como amostras nos testes de imagem. Os testes de áudio e vídeo usaram amostras técnicas em diretórios temporários.
- **Histórico e backup** mostra as revisões do projeto e salva estrutura, histórico, manifesto e originais em uma pasta própria da cópia. A API recalcula o SHA-256 durante a cópia e recusa divergências.
- O SQLite do ARTIFEX usa WAL, foreign keys e duas migrações versionadas. Alterações e recibos são transacionais. A recuperação move mídia publicada sem confirmação para `recovery/uploads` e preserva seus bytes.

## Verificação executada

| Execução | Resultado |
|---|---|
| `npm run typecheck`, `npm run lint`, `npm run build` | Passaram |
| `python -m pytest -q --tb=short` com as portas da sessão isolada | 43 testes passaram. 30 de API e 13 no Edge |
| `test_workspace_restart.py` | O processo de API de teste foi encerrado e relançado na mesma raiz. Projeto, episódio, cena, take, histórico e bytes da mídia foram recuperados |
| `test_workspace.py` | Integridade SQLite, migração aditiva, concorrência, idempotência, escopo de IDs, limites, MIME, junctions, recuperação e backup verificados |
| `test_workspace_ui.py` | Criação de duas cenas e três takes, edição e ordem, arquivamento e restauração, upload, prévia, reabertura e download do manifesto |
| `python -m ruff check services/api tests` e `python -m ruff format --check services/api tests` | Passaram |
| `python scripts/validar_blueprint.py` | 22 arquivos exigidos, 6 referências e 7 contratos verificados |
| `git diff --check` | Passou |

Uma repetição da jornada encontrou falha intermitente ao carregar a Biblioteca. A abertura passou a reaproveitar o projeto já carregado pelo catálogo, e a interface repete uma vez leituras que falham por conexão ou erro do servidor. O teste do Edge força uma resposta temporária 503 no catálogo e verifica a recuperação antes do upload.

## Capturas e operação

- Projeto de teste em [1440×900](fase_02_projeto_1440x900.png) e [390×844](fase_02_projeto_390x844.png).
- Biblioteca de teste em [1440×900](fase_02_biblioteca_1440x900.png) e [390×844](fase_02_biblioteca_390x844.png).
- A sessão local usa as portas `5178` e `8016`, com `storage/data` como raiz de uso. Os testes que gravam registros usaram raízes isoladas.

O proxy de desenvolvimento usa o token da sessão do host. Um processo local com acesso ao proxy consegue reproduzir cabeçalhos do navegador. O empacotamento com canal nativo e a restauração de backup estão previstos para a Fase 07.

A [Fase 03](../prompts/FASE_03_MOTORES.md) liga o catálogo de motores, o MCP do ARTIFEX e a fila ao primeiro fluxo qualificado do ComfyUI.
