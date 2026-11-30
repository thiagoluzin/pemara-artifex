# Fase 21 — Qualidade de vídeo no Cinema, Singularity V2, cache curto no gateway e auto-start

Registro da execução em 2026-11-29 / 2026-11-30 para corrigir a degradação visual nos takes de vídeo do Cinema, ativar o modelo `MiniMax H3 Singularity V2 (+ Áudio)`, expor perfil/resolução na cápsula do Cinema, reduzir rajadas de validação no Maestro pelo gateway `:5190` e disponibilizar o instalador de auto-start Windows.

## Causas-raiz identificadas e correções

1. **Extrapolação espectral agressiva (`SpectrumApplyMiniMaxH3`) em agendas curtas (`services/api/app/generation/quick_video.py`):**
   - Os modos `draft` (antes 6 passos), `production` (antes 10 passos) e todos os fluxos destilados de 8 passos rodavam com `SpectrumApplyMiniMaxH3` ativo (`warmup_steps=1`, `tail_actual_steps=1`), substituindo passos de difusão por previsão linear e degradando nitidez, cor e estabilidade de quadros.
   - `TIERS` passou a `draft: (1024, 576, 10)`, `production: (1088, 608, 14)`, `hero: (1344, 768, 18)` e `master: (1344, 768, 20)` (preservando resoluções e `master = 20`).
   - `SpectrumApplyMiniMaxH3.inputs.enabled` passou a `steps >= 20`, garantindo 100% de passos reais do UNet em `draft`, `production`, `hero` e nos modelos destilados (`FastH3 8-Step V2`, `FastH3-Omni`, `FastH3-Omni · Willian`, `Singularity V2`).
   - Aplicado `shift_video = 12.0` para todos os perfis H3 base/Omni/Singularity (mantendo `10.0` em `FastH3 8-Step V2`).

2. **Compressão H.264 default no `SaveVideo` (`quick_h3.json`, `pika_native.json`, `h3_fl2va.json`):**
   - No ComfyUI `0.45.0` (`comfy_extras/nodes_video.py`), `format.codec = "h264"` sem opções explícitas deixava `crf=None`, gerando MP4s abaixo de 1 Mbps com macroblocking severo.
   - Todos os três grafos agora configuram `"format.codec.encoding": "re-encode"` e `"format.codec.encoding.crf": 16.0`.

3. **Prompt cinematográfico determinístico e ativação do `Singularity V2` (`quick_video.py`, `contracts.py`, `generation-request.schema.json`, `model_licenses.json`):**
   - Criado `_compose_prompt(request)` anexando instruções objetivas de coerência temporal a 24 fps, preservação de identidade/iluminação das referências e estilo conforme `contentKind`.
   - Ativado `h3_singularity_v2` (`Minimax-h3_Singularity_ref2va_v2_pruned_int8.safetensors`, `20.967.647.456` bytes, SHA-256 `d7637c2c35cd30facd9e93778c491f6d82f91c4a441aecbdb4c384a62a5f3d9f`), com `ref_image_size="max"`, áudio nativo (`LTXVAudioVAEDecode`) e validação de faixa de áudio em `finish()`.

4. **Controles na cápsula do Cinema (`apps/web/src/components/CinemaControls.tsx`, `GenerationJobs.tsx`, `generation.ts`):**
   - Seletor `Perfil do vídeo` (`Draft`, `Production`, `Hero`, `Master`) e badge `.flow-spec-badge` com resolução real, passos e indicador `áudio` visíveis diretamente na cápsula `.flow-capsule-pills`.
   - `Motor de vídeo` preservado dentro de `<details className="cinema-options">` (recolhido por padrão no modo Simples, conforme Regra 2 de `AGENTS.md` e `tests/test_home.py`).

5. **Cache curto de sessão no gateway (`services/api/artifex_web.py`, `scripts/start_web.ps1`, `scripts/start_studio.ps1`):**
   - Cache em memória limitado a `SESSION_CACHE_MAX = 256` indexado por `SHA-256` do cookie `maestro_session` para leituras `GET`/`HEAD` (`session_cache_ttl` / `ARTIFEX_SESSION_CACHE_TTL`, padrão `0` em módulo/testes e `5 s` em `start_studio.ps1`).
   - Escritas (`POST`/`PATCH`/`PUT`/`DELETE`) sempre revalidam diretamente no Maestro; `POST /logout` ou `401` invalidam a entrada imediatamente.

6. **Script de auto-start Windows (`scripts/install_autostart.ps1`):**
   - Script compatível com PowerShell 5.1/7 para registrar a tarefa agendada `Pemara ARTIFEX Web` apontando para `scripts/start_studio.ps1` via executável PowerShell estável (evitando `WindowsApps\OpenAI.CodexPrimaryRuntime*`), com modo `-PrintOnly` para inspeção prévia.

## Verificações executadas

| Verificação | Comando / Origem | Resultado observado |
|---|---|---|
| AST PowerShell + `-PrintOnly` | `Parser::ParseFile` (`install_autostart.ps1`, `start_studio.ps1`, `start_web.ps1`) + `install_autostart.ps1 -PrintOnly ...` | `AST_OK` nos 3 scripts; saída `-PrintOnly` resolvida com `C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe` e `-SessionCacheTtl 5` |
| Lint, Typecheck & Build Web | `npm --prefix apps/web run lint`, `typecheck`, `build` | `0` erros/avisos; `vite build` em `1.22 s` (`index-UIl5V_L1.js`) |
| Ruff & Blueprint | `python -m ruff check services/api tests` + `python scripts/validar_blueprint.py` | `All checks passed!`; blueprint `OK` |
| Suíte API (`pytest`) | `python -m pytest services/api/tests -q --tb=short` | `133 passed, 2 skipped` (`0` falhas, incluindo novos testes em `test_quick_generation.py` e `test_artifex_web.py`) |
| Suíte E2E (`Playwright`) | `python scripts/test_web_windows.py` | `29 passed` em `35.28 s` (`0` falhas) |
| Sessão ao vivo RTX 5090 | `scripts/stop_studio.ps1` + `scripts/start_studio.ps1 ... -SessionCacheTtl 5` | `:8016` HTTP `200`, `:5178` HTTP `200`, `:5190` HTTP `401` (`MAESTRO_LOGIN_REQUIRED`) / `/login` `200`, `:8196` `200`, `:8197` `200`; Maestro `:9501` (`46600`) e `:8188` (`34268`) intactos |
| Catálogo e opções ao vivo | `GET /v1/engines` e `GET /v1/cinema/options` via `:5178` | `16/16` motores `available` (incluindo `h3_singularity_v2`); `workerReady=True`; `tiers` `10/14/18/20` |

## Pendências

- Executar `scripts/install_autostart.ps1` sem `-PrintOnly` (se desejar atualizar a tarefa agendada `Pemara ARTIFEX Web` no computador) e gerar um novo take real de validação artística no Cinema após a Fase 21.
- A rota de efeitos sonoros (`sfx`) segue retornando `SONUS_SFX_ENGINE_UNAVAILABLE` por não integrar novo modelo nesta fase.
