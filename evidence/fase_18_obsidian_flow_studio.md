# Fase 18 — Interface Obsidian Flow Studio e ativação completa dos runtimes RTX 5090

29/11/2026. Esta fase consolida a migração da interface do ARTIFEX para o shell **Obsidian Flow Studio** (inspirado em Google Flow + Higgsfield AI, respeitando os tokens e regras de segurança de `AGENTS.md`), corrige avisos/portabilidade nos scripts e ativa todos os runtimes locais dedicados com a base de produção de 10 projetos.

## O que mudou nesta fase

- **Shell principal e fluxos criativos (`#inicio`, `#cinema`, `#imago`, `#flow`):**
  - Navegação horizontal por pills no desktop (`>= 861 px`) e gaveta deslizante móvel (`<= 860 px`) sem barra lateral fixa (`apps/web/src/App.tsx`, `TopBar.tsx`, `Sidebar.tsx`, `Hero.tsx`).
  - `#inicio` com cartões `16:9` ilustrados (`ProjectTileArt`), filtro por categoria (`Todos`, `Filmes`, `Fotografia`, `Séries`) e atalhos para Cinema e Scenebuilder.
  - `#cinema` e `#imago` com barra superior `.hf-studio-topbar`, cápsula de prompt flutuante centralizada, gatilho `◎ Câmera` + popover de 8 movimentos físicos em Cinema (`Livre`, `Push-in`, `Pull-out`, `Órbita D`, `Órbita E`, `Grua ↑`, `Handheld`, `Rack focus`) e vitrine **Estilos Visuais · Imago** + pills integrados em Imago.
  - `#flow` com monitor contínuo (`ProgramMonitor`), timeline em filmstrip, prévia em modo teatro com presets rápidos (`16:9 · Full HD`, `16:9 · H3 Nativo`, `9:16 · Vertical`) e ação `+` na trilha.
- **Estúdios secundários e divisão de bundles (`React.lazy`):**
  - `#projetos` em grade visual `16:9` com badges de status (`No G:`, `Arquivado` ou data) e ações compactas (`ProjectsView.tsx`).
  - `#modelos` e `#perfis` em grade Bento Obsidian com filtro por mídia (`Todos`, `Vídeo`, `Imagem`, `Áudio`), badges `Disponível` / estado e `Origem e licenças` (`GenerationJobs.tsx`).
  - `#biblioteca` com toolbar Flow e `MediaLightbox` integrado (`LibraryView.tsx`).
  - `#musica` com grid `.sonus-narration-grid` de duas colunas em `sonus.css` / `MusicWorkspace.tsx` e `#sonus` com grade informativa + atalhos de projeto (`SonusWorkspace.tsx`).
  - Code-splitting em `App.tsx` para `ProjectWorkspace`, `LibraryView`, `FlowWorkspace`, `SonusWorkspace` e `MusicWorkspace`, com `ModelsView` importado estaticamente junto de `ProjectGenerations` (zero avisos do Vite).
- **Portabilidade Windows PowerShell 5.1 (`scripts/dev_start.ps1`):**
  - Substituído `-Environment $cinemaEnvironment` (exclusivo do PowerShell 7+) por aplicação/restauração explícita via `[Environment]::SetEnvironmentVariable` no bloco de arranque do ComfyUI Cinema (`:8197`).

## Validações executadas

| Verificação | Resultado observado |
| --- | --- |
| `npm --prefix apps/web run lint` | 0 erros, 0 avisos |
| `npm --prefix apps/web run typecheck` | 0 erros (`tsconfig.json` e `tsconfig.node.json`) |
| `npm --prefix apps/web run build` | Concluído em `1.19 s`, zero avisos de chunk/import (`apps/web/dist` atualizado) |
| `python -m ruff check services/api tests` | `All checks passed!` |
| `python scripts/validar_blueprint.py` | `OK - 22 arquivos exigidos; 6 repos; 8 contracts.` |
| `python scripts/consolidar_documentacao.py --check` | `Manuais conferidos.` |
| `python -m pytest services/api/tests -q --tb=short` | `128 passed, 2 skipped in 103.33s` |
| `python scripts/test_web_windows.py` | `28 passed in 40.49s` |
| Playwright ao vivo (`1440×900` em `#inicio`, `#modelos`, `#cinema`, `#imago`, `#flow`, `#sonus`) | `0` `pageerror`, `0` respostas HTTP `>= 400`, `scrollWidth <= clientWidth` em todas as telas |

## Runtimes ativos na sessão local (`http://127.0.0.1:5178/` e `https://artifex.pemaratech.com.br/`)

- **Base ativa:** `E:\Pemara\artifex\storage\dev\fase_04_demo\data_7581f8b4e9b7` (10 projetos carregados).
- **Capabilities confirmadas em `/v1/capabilities` e `/v1/sonus`:**
  - `assistant`: `available` (`CODEX_SESSION_READY`)
  - `generation`: `available` (`LOCAL_IMAGE_READY`, ComfyUI dedicated `127.0.0.1:8196`)
  - `cinemaGeneration`: `available` (`LOCAL_VIDEO_READY`, ComfyUI Cinema `127.0.0.1:8197`)
  - `sonus.narration`: `available` (`LOCAL_NARRATION_READY`, Drama 3 `0.2.1`)
  - `sonus.convert`: `available` (`LOCAL_CONVERSION_READY`, `audiocpp_cli.exe` + `SeedVC`)
- **Todos os 15 motores em `/v1/engines` com `status=available` (`reasons=[]`):** `minimax_h3_image`, `qwen_image_21`, `qwen_image_21_fix`, `hidream_o1`, `minimax_h3_video`, `fasth3_text_video`, `h3_base_native`, `fasth3_omni`, `fasth3_omni_willian`, `pika_flex`, `h3_choreography`, `drama3_local`, `seed_vc_local`, `yue2_local`, `ace_step_local`.
- **Gateway e isolamento:** `http://127.0.0.1:5190/login` respondeu `200` com validação Maestro (`127.0.0.1:9501`) intacta e ComfyUI do Maestro (`127.0.0.1:8188`) preservado sem interferência.

## Pendências conhecidas

- **Sessão real no domínio público:** a autenticação interativa de conta real do Maestro pelo domínio `https://artifex.pemaratech.com.br/` permanece com o proprietário (o gateway `:5190` e o túnel `cloudflared` estão ativos e respondendo).
- **Motor de SFX avulso no Sonus:** `/v1/sonus` reporta `sfx.status=unavailable` (`SONUS_SFX_ENGINE_UNAVAILABLE`), conforme esperado sem motor de efeitos dedicado configurado nesta etapa.
