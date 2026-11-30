# Fase 22 — Auto-start Windows e Sonus Foley/SFX com MMAudio local

Registro da execução em 2026-11-30 para ativar a tarefa agendada de auto-start do estúdio completo no Windows (`Pemara ARTIFEX Web`) e integrar geração local de efeitos sonoros (`sfx`) e Foley sincronizado a vídeo (`video_foley`) com **MMAudio `large_44k_v2`** (44,1 kHz estéreo) no módulo **Sonus**.

## Alterações entregues

1. **Auto-start real no Windows (`scripts/install_autostart.ps1`, `scripts/start_studio.ps1`, `scripts/dev_start.ps1`):**
   - Adicionados `-FoleyRoot` (`ARTIFEX_FOLEY_ROOT`) e `-FoleyClip` (`ARTIFEX_FOLEY_CLIP`) em [dev_start.ps1](../scripts/dev_start.ps1), [start_studio.ps1](../scripts/start_studio.ps1) e [install_autostart.ps1](../scripts/install_autostart.ps1).
   - Registrada efetivamente a tarefa agendada `\Pemara ARTIFEX Web` para `PC_GERAL_THIAGO\admin_remoto` (`AtLogOn`, executável `C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe`), invocando `scripts/start_studio.ps1` com todos os runtimes da RTX 5090 (`DataRoot`, `ComfyRoot` `:8196`/`:8197`, `Drama 3`, `Seed-VC`, `MMAudio Foley`, `artifex-web.yml` e `-SessionCacheTtl 5`).

2. **Runtime isolado e contratos Sonus Foley/SFX (`sonus_foley_runtime.py`, `sonus_foley.py`, `contracts.py`, `sonus_run.py`):**
   - Criado [sonus_foley_runtime.py](../services/worker/sonus_foley_runtime.py) executado no ambiente isolado do MMAudio com `HF_HUB_OFFLINE=1` e `MMAUDIO_CLIP_MODEL=local-dir:...`, suportando `sfx` (texto para áudio) e `video_foley` (vídeo do projeto + prompt), codificando WAV PCM 16 bits estéreo 44,1 kHz via FFmpeg com recibo `wavSha256`.
   - Criado [sonus_foley.py](../services/api/app/generation/sonus_foley.py) (`FoleyRegistry`, perfil `sonus_foley_v1`, motor `mmaudio_local`, 1 a 15 segundos) com cancelamento cooperativo via `run_local_voice_worker` e validação `ffprobe` de vídeo fonte em `foley_video_source()`.
   - Integrado em [config.py](../services/api/app/config.py), [contracts.py](../services/api/app/generation/contracts.py), [assistant/contracts.py](../services/api/app/assistant/contracts.py), [bridge.py](../services/api/app/assistant/bridge.py), [generation-request.schema.json](../contracts/generation-request.schema.json), [service.py](../services/api/app/generation/service.py), [worker.py](../services/api/app/generation/worker.py), [sonus_run.py](../services/api/app/generation/sonus_run.py), [routes/sonus.py](../services/api/app/routes/sonus.py), [routes/generation.py](../services/api/app/routes/generation.py) e [model_licenses.json](../references/model_licenses.json).
   - Restaurados os hardlinks locais quebrados de `config.json` (`1.403` bytes) e `bigvgan_generator.pt` (`489.041.291` bytes, SHA-256 `d9fe7ec6bd0b44ed9d66973d5012d8181c1570b01e5c72df51973e241dccd357`) dentro de `D:\PemaraAI\huggingface-home\hub\models--nvidia--bigvgan_v2_44khz_128band_512x\snapshots\95a9d1dcb12906c03edd938d77b9333d6ded7dfb` a partir dos blobs existentes no mesmo volume.

3. **Interface Sonus (`SonusMedia.tsx`, `SonusWorkspace.tsx`, `GenerationJobs.tsx`, `generation.ts`, `useCodexConversation.ts`):**
   - Adicionado `FoleyForm` na aba **Sonorizar vídeo** de `#sonus` com sugestões rápidas, prompt negativo opcional, seleção opcional de vídeo do projeto com prévia, duração configurável de 1 a 15 s e retorno sincronizado (`ConvertedPreview`) na biblioteca e nos resultados.

## Verificações executadas

| Verificação | Comando / Origem | Resultado observado |
|---|---|---|
| AST PowerShell | `Parser::ParseFile` (`dev_start.ps1`, `start_studio.ps1`, `start_web.ps1`, `install_autostart.ps1`) | `AST_OK` nos 4 scripts |
| Tarefa agendada Windows | `install_autostart.ps1 ...` + `schtasks /Query /TN "Pemara ARTIFEX Web" /XML` | Tarefa `\Pemara ARTIFEX Web` registrada para `AtLogOn` com `powershell.exe`, `-FoleyRoot`, `-FoleyClip` e `-SessionCacheTtl 5` |
| Lint, Typecheck & Build Web | `npm --prefix apps/web run lint`, `typecheck`, `build` | `0` erros/avisos; `vite build` em `1.22 s` |
| Ruff & Blueprint | `python -m ruff check services/api tests services/worker/sonus_foley_runtime.py` + `validar_blueprint.py` | `All checks passed!`; `OK - 22 arquivos exigidos; 6 repos; 8 contracts.` |
| Smoke test GPU real MMAudio | `sonus_foley_runtime.py` offline (`HF_HUB_OFFLINE=1`, RTX 5090, 3 s) | `FOLEY_SMOKE_OK: large_44k_v2 mmaudio_large_44k_v2.pth rate=44100 ch=2 samples=133120` (`pcm_s16le`) |
| Suíte API (`pytest`) | `python -m pytest services/api/tests -q --tb=short` | `134 passed, 2 skipped` (`0` falhas, incluindo `test_sonus_foley_sfx_and_video_foley_flow`) |
| Suíte E2E Playwright | `python scripts/test_web_windows.py` | `29 passed` em `41.65 s` (`0` falhas) |
| Sessão ao vivo RTX 5090 | `stop_studio.ps1` + `start_studio.ps1 ... -FoleyRoot ... -FoleyClip ...` | `:8016` `200`, `:5178` `200`, `:5190` `401`/`200`, `:8196` `200`, `:8197` `200`; Maestro `:9501` (`46600`) e `:8188` (`34268`) intactos |
| Catálogo & Sonus ao vivo | `GET /v1/engines` e `GET /v1/sonus` via `:5178` | **`17/17` motores `available`** (incluindo `mmaudio_local`); `/v1/sonus` retorna `sfx.status="available"` e `reason="LOCAL_FOLEY_READY"` |

## Pendências

- Validação interativa pelo proprietário de um take real na aba `#sonus` -> `Sonorizar vídeo` e após reinicialização completa do Windows pelo logon automático.
