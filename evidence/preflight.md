# ARTIFEX — Preflight da Fase 00

Verificado em 24/11/2026 no Windows de 64 bits, na pasta do ARTIFEX. O inventário foi somente leitura.

| Componente | Resultado |
|---|---|
| Git | 2.53.0.windows.3. A pasta inicial não tinha repositório próprio |
| Node / npm | 24.16.0 / 11.17.0 |
| Python | 3.11.9 |
| Rust / Cargo | 1.99.1 / 1.99.1 |
| FFmpeg / ffprobe | 8.1.1 |
| PowerShell | 7.6.9 |
| Edge / Playwright | 158.0.4370.33 / 1.60.0 |
| Codex CLI | 0.171.0-alpha.13. `codex app-server --help` anuncia o transporte stdio |
| GPU | RTX 5090, 32607 MiB totais e 31441 MiB em uso no instante da consulta `nvidia-smi` |

## Runtime e portas

- `8000` e `5173` tinham listeners preexistentes em `127.0.0.1`. A sessão de teste usou `8016` para a API e `5178` para a Home.
- `comfyui-local.server_info` informou runtime em `127.0.0.1:8188` e comfy-cli 1.17.0. A consulta de atualização atingiu timeout. `comfyui-local.system_stats` confirmou ComfyUI 0.43.2, Python 3.11.9 e PyTorch 2.14.0+cu130. Esses dados registram a saúde do runtime no momento da consulta. A qualificação de motores pelo ARTIFEX está pendente.
- O teste local de protocolo executou `codex app-server --listen stdio://` com MCPs desabilitados para o processo de teste. `initialize` retornou sucesso e o cliente enviou `initialized`. Esse teste verificou o transporte. A sessão de conversa da aplicação será validada na Fase 01.

## Comandos de inventário

`git rev-parse --show-toplevel`, `git --version`, `node --version`, `npm --version`, `python --version`, `rustc --version`, `cargo --version`, `ffmpeg -version`, `ffprobe -version`, `nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader`, `Get-NetTCPConnection` e `scripts/preflight_somente_leitura.ps1`. As operações com ComfyUI foram conduzidas pelo MCP.
