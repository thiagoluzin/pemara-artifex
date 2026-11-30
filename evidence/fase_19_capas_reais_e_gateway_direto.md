# Fase 19 — Capas reais de projetos (`coverUrl`), cards media-first e gateway web direto na FastAPI

29/11/2026. Esta etapa integra miniaturas reais das produções nas galerias de projeto, limpa os cartões concluídos no feed visual e remove o Vite dev server do caminho de proxy do gateway web autenticado.

## O que mudou

- **Backend (`/v1/projects` + teste unitário):**
  - `ProjectCard` (`services/api/app/workspace/contracts.py`) passa a incluir `coverUrl: str | None = None`.
  - `Projects.list` (`services/api/app/persistence/projects.py`) consulta o ativo visual (`video` ou `image`) mais recente do projeto e retorna `/v1/assets/{id}/thumbnail` apenas quando `not project["archivedOnDisk"]`.
  - Adicionado `test_project_list_exposes_latest_visual_cover_url` em `services/api/tests/test_workspace.py`.
- **Frontend (`apps/web/src`):**
  - `ProjectTileCover` (`ProjectsView.tsx`) exibe a capa real em `16:9` com zoom sutil ao passar o mouse e fallback automático para `ProjectTileArt` quando `coverUrl` estiver ausente ou falhar.
  - `GenerationJobCard` (`GenerationJobs.tsx`) adota layout media-first em jobs concluídos (`completedMedia`): mídia em destaque no topo, pílula compacta de estado + motor logo abaixo, omitindo a barra `<progress> 100%` e o contador de tentativa (preservados para jobs em fila/execução/recusa).
  - Padronizados botões pill em `Baixar vídeo` (`CinemaResults.tsx`), `Voltar à criação` (`App.tsx`) e adicionado atalho `Abrir no Flow →` no cabeçalho do projeto (`ProjectWorkspace.tsx`), com regras responsivas em `studio-flow.css`.
- **Gateway web direto na FastAPI (`scripts/dev_start.ps1`):**
  - Adicionado parâmetro opcional `-BridgeToken` em `dev_start.ps1`, permitindo iniciar a sessão com token compartilhado efêmero em memória para o gateway `127.0.0.1:5190` encaminhar `/v1/*` diretamente à FastAPI (`http://127.0.0.1:8016`) com `-BridgeOrigin http://127.0.0.1:5178`.

## Verificações executadas

| Verificação | Resultado observado |
| --- | --- |
| `npm --prefix apps/web run lint` | 0 erros, 0 avisos |
| `npm --prefix apps/web run typecheck` | 0 erros |
| `npm --prefix apps/web run build` | Concluído em `1.20 s`, 0 avisos |
| `python -m ruff check services/api tests` | `All checks passed!` |
| `python scripts/validar_blueprint.py` | `OK - 22 arquivos exigidos; 6 repos; 8 contracts.` |
| `python scripts/consolidar_documentacao.py --check` | `Manuais conferidos.` |
| `python -m pytest services/api/tests -q --tb=short` | `129 passed, 2 skipped in 101.91s` |
| `python scripts/test_web_windows.py` | `28 passed in 40.50s` |
| Prontidão ao vivo RTX 5090 & gateway | `15/15` motores `available`, `8/10` projetos com `coverUrl` HTTP `200`, `127.0.0.1:5190/login` (`200`), `/v1/projects` sem sessão (`401`), Maestro `:9501` e `:8188` intactos |
| Auditoria visual (`1440×900` e `390×844` em `#inicio`, `#projetos`, `#avulsos`, `#imago`, `#cinema`, projeto) | `0` `pageerror`, `0` HTTP `>= 400`, `scrollWidth <= clientWidth` em todas as telas |
