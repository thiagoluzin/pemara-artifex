# Fase 20 — Operação 1-clique do estúdio RTX 5090, portabilidade de volume e regressão E2E

29/11/2026. Esta etapa entrega scripts operacionais completos em PowerShell 5.1/7 para inicialização e parada isoladas do estúdio com os runtimes da RTX 5090 e gateway direto na FastAPI, remove a unidade `"G:"` fixa das mensagens de arquivamento em disco, adiciona suíte de regressão Playwright para as Fases 18–19 e consolida os manuais unificados.

## O que foi entregue

- **Operação 1-clique (`scripts/start_studio.ps1` e `scripts/stop_studio.ps1`):**
  - `start_studio.ps1`: inicia e aguarda o ComfyUI Imago dedicado (`:8196`, isolado de `:8188` e registrando `storage/dev/imago_session.json`), gera token efêmero de ponte (`RandomNumberGenerator::Create`), sobe `dev_start.ps1` com Codex, Cinema (`:8197`), base e runtimes de áudio (`Drama 3` e `Seed-VC`) e conecta `start_web.ps1` diretamente à FastAPI (`-UpstreamUrl`, `-BridgeOrigin`, `-BridgeToken`). Compatível com Windows PowerShell 5.1 e PowerShell 7.
  - `stop_studio.ps1`: encerra `dev_stop.ps1` mais os registros proprietários de `storage/web/session.json` (`gateway` e `tunnel`) e `storage/dev/imago_session.json` conferindo `StartTime.ToFileTimeUtc()`, preservando Maestro (`:9501`) e ComfyUI legado (`:8188`).
- **Portabilidade de volume em arquivo morto (`services/api/app/persistence/project_archive.py`):**
  - Criado `archive_volume_label(target: Path) -> str`, removendo literais `"G:"` nas mensagens de erro (`PROJECT_ARCHIVE_OFFLINE`, `PROJECT_ARCHIVE_SPACE_LOW` e `PROJECT_ARCHIVE_INVALID`).
  - Adicionado `test_archive_volume_label_derives_configured_drive` em `services/api/tests/test_project_storage.py`.
- **Regressão Playwright (`tests/test_home.py`):**
  - Adicionado `test_obsidian_flow_covers_camera_popover_imago_looks_and_models_filters`, exercitando capa real `.flow-tile-cover` e filtros em `#inicio`, gatilho e diálogo `Direção de câmera Higgsfield` em `#cinema`, vitrine `Estilos Visuais · Imago` em `#imago`, cards concluídos sem `<progress>` em `#avulsos`, filtros Bento em `#modelos`, atalho `Abrir no Flow →` no projeto e ausência de overflow em `1440×900` e `390×844`.
- **Documentação canônica e manuais:**
  - Atualizados `docs/13_ROADMAP_E_TAREFAS.md` (Fases 18–20) e `docs/17_WEB_DOMINIO.md` (gateway direto na API + scripts 1-clique), com manuais `DOCUMENTACAO_UNIFICADA.md` e `ARTIFEX_DOCUMENTACAO_UNIFICADA.md` regenerados por `scripts/consolidar_documentacao.py`.

## Verificações executadas

| Verificação | Resultado observado |
| --- | --- |
| Parser AST PowerShell (`start_studio.ps1`, `stop_studio.ps1`, `dev_start.ps1`) | `AST_OK` em todos os arquivos |
| `npm --prefix apps/web run lint`, `typecheck`, `build` | 0 erros, 0 avisos (`vite build` em `1.32 s`) |
| `python -m ruff check services/api tests` | `All checks passed!` |
| `python scripts/validar_blueprint.py` | `OK - 22 arquivos exigidos; 6 repos; 8 contracts.` |
| `python scripts/consolidar_documentacao.py --check` | `Manuais conferidos.` |
| `python -m pytest services/api/tests -q --tb=short` | `130 passed, 2 skipped in 112.69s` |
| `python scripts/test_web_windows.py` | `29 passed in 43.00s` |
| Sessão ao vivo (`task-1381`) | API `:8016=200`, Vite `:5178=200`, Gateway `:5190/login=200`, ComfyUI Imago `:8196=200`, Cinema `:8197` ativo, Maestro `:9501` e `:8188` intactos |
