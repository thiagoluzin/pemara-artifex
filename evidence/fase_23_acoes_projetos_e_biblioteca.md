# Evidência — Fase 23: Ações de Arquivar e Apagar em Projetos e Biblioteca

- **Data:** 2026-11-30
- **Escopo:**
  1. Expor diretamente nos cards de projetos da tela inicial (`#inicio` — "Projetos recentes") e no cabeçalho de `#flow/<id>` as ações `Arquivar no G:`, `Restaurar` e `Apagar` (`ProjectStorageActions`).
  2. Implementar arquivamento/restauração (`PATCH /v1/assets/{asset_id}`) e exclusão definitiva (`POST /v1/assets/{asset_id}/delete`) para mídias da Biblioteca (`#biblioteca`), com proteção referencial (`409 ASSET_IN_USE`), diálogo de confirmação humana e abas `Ativos` / `Arquivados`.

## Causa raiz identificada
1. **Projetos (`#inicio` e `#flow`):**
   - `App.tsx` renderizava `<ProjectLinks gallery items={savedProjects} />` sem passar `onFinish` e `onRefresh`, deixando os cards de "Projetos recentes" na página inicial (`#inicio`) apenas com `Flow →` oculto até hover, sem `ProjectStorageActions`.
   - `FlowWorkspace.tsx` não incluía `ProjectStorageActions` na barra de ações do projeto.
2. **Biblioteca (`#biblioteca`):**
   - Não existiam endpoints de arquivamento nem exclusão individual na tabela `assets`, nem UI em `LibraryView.tsx` para arquivar, restaurar, baixar ou apagar mídias.

## Alterações aplicadas
- **Banco e pacotes (`services/api/app/persistence/`):**
  - `migrations/0010_asset_archive.sql`: adiciona coluna `archived_at TEXT` e índice `idx_assets_project_status` em `assets`.
  - `database.py`: inclui `0010_asset_archive.sql` em `MIGRATIONS`.
  - `project_packages.py`: retrocompatibilidade em `_catalog()` com `asset.setdefault("archived_at", None)` ao importar ZIPs antigos.
  - `projects.py`: subquery de `cover_asset_id` ignora mídias arquivadas (`a.archived_at IS NULL`) e máscaras `imago_mask`.
- **API de mídias (`services/api/app/`):**
  - `workspace/contracts.py`: `archivedAt` em `Asset`, além de `AssetPatch`, `AssetDeletion` e `AssetDeletionReceipt`.
  - `persistence/assets.py`: suporte a `status` (`active`/`archived`/`all`) em `Assets.list()`, `Assets.patch()` com idempotência + revisão do projeto (`asset.archived`/`asset.restored`), e `Assets.delete()` com checagem de referências (`clips`, `sonus_voice_profiles`, `voice_consents`, `take_versions`, `characters.references_json`, `jobs` ativos -> `409 ASSET_IN_USE`), exclusão de máscaras `imago_mask` filhas e remoção segura da pasta em disco.
  - `routes/assets.py`: filtro `status` em `GET /v1/assets`, `PATCH /v1/assets/{asset_id}` e `POST /v1/assets/{asset_id}/delete` sob `WorkspaceJSONRoute` e `backup_slot`.
- **Frontend (`apps/web/src/`):**
  - `App.tsx`, `ProjectsView.tsx` e `FlowWorkspace.tsx`: rodapé persistente com `Flow →`, `Arquivar no G:`, `Restaurar` e `Apagar` nos cards de `#inicio` e ações no cabeçalho de `#flow`.
  - `AssetStorageActions.tsx`: componente com botões `Arquivar`/`Restaurar` e `Apagar` + `<dialog>` de confirmação `Apagar mídia definitivamente`.
  - `LibraryView.tsx`, `ProjectWorkspace.tsx`, `types.ts`, `studio-flow.css`: abas `Ativos`/`Arquivados`, `Baixar`, rodapé `.asset-tile-footer` nos cards, histórico de eventos de mídia e estilos Obsidian compatíveis com mobile (`390px`) e desktop (`1440px`).
- **Testes:**
  - `services/api/tests/test_asset_storage.py`
  - `tests/test_workspace_ui.py` (`test_home_project_actions_and_library_archive_delete`)

## Verificações executadas
- `npm --prefix apps/web run lint` -> OK (`0` erros/avisos)
- `npm --prefix apps/web run typecheck` -> OK
- `npm --prefix apps/web run build` -> OK (`vite build` 1.24s)
- `python -m ruff check services/api tests` -> `All checks passed!`
- `python scripts/validar_blueprint.py` -> OK (`22 arquivos exigidos; 6 repos; 8 contracts`)
- `python scripts/consolidar_documentacao.py --check` -> `Manuais conferidos.`
- `python -m pytest services/api/tests` -> `136 passed, 2 skipped` (em 108.35s)
- `python scripts/test_web_windows.py` -> `30 passed in 42.47s` (após re-execução limpa de flake pontual de `video.seeking` na 1ª passada)
- Estúdio reiniciado (`stop_studio.ps1` + `start_studio.ps1`):
  - `http://127.0.0.1:8196/system_stats` -> `200 ok`
  - `http://127.0.0.1:8197/system_stats` -> `200 ok`
  - `http://127.0.0.1:5178/v1/engines` -> `200 (17/17 available)`
  - `http://127.0.0.1:5178/v1/sonus` -> `200 (sfx=available, reason=LOCAL_FOLEY_READY)`
  - `http://127.0.0.1:5178/v1/assets?status=active` -> `200 (items=30)` e `?status=archived` -> `200 (items=0)`
  - `http://127.0.0.1:5190/login` -> `200`
  - `https://artifex.pemaratech.com.br/login` -> `200`, `https://artifex.pemaratech.com.br/` -> `303`
