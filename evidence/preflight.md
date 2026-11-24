# ARTIFEX — Preflight somente leitura

**Data/hora (UTC):** 2026-11-24T08:40:00Z
**Escopo:** somente leitura; nenhum arquivo/serviço foi modificado pelo preflight.
**Repositório:** `E:\Pemara\artifex` (pasta nova, independente do Maestro)

## Integridade do kit

- `PEMARA_ARTIFEX_KIT_INKLING_2.zip` extraído para a raiz do projeto.
- Verificação SHA-256 de `SHA256SUMS.txt`: **64/64 arquivos OK** (0 mismatch, 0 missing).

## Ferramentas (somente leitura)

| Ferramenta | Resultado |
|---|---|
| git | OK — `C:\Program Files\Git\cmd\git.exe` |
| node | OK — `v24.16.0` (`C:\Program Files\nodejs\node.exe`) |
| npm | OK — `11.17.0` |
| python | OK — `Python 3.11.9` (`C:\Program Files\Python311\python.exe`) |
| py | OK — `C:\WINDOWS\py.exe` |
| rustc | OK — `rustc 1.99.1 (58cf8f9c3 2026-10-13)` |
| cargo | OK — `cargo 1.99.1 (5f94df478 2026-08-27)` |
| ffmpeg | OK — `8.1.1-essentials_build-www.gyan.dev` |
| ffprobe | OK — `8.1.1-essentials_build-www.gyan.dev` |
| nvidia-smi | OK — `C:\WINDOWS\system32\nvidia-smi.exe` |
| arquitetura | 64-bit Windows (`WindowsPE`) |

## GPU / VRAM

- GPU: **NVIDIA GeForce RTX 5090**
- VRAM total: `32607 MiB` (nvidia-smi) / `34162016256 bytes` (ComfyUI system_stats, cuda:0)
- VRAM usada (nvidia-smi): `31851 MiB` — o runtime ComfyUI do Maestro está ativo e usando a GPU.
- VRAM livre (ComfyUI): `5697654784 bytes` (~5,3 GiB)

## ComfyUI (loopback, somente leitura)

- Porta `8188` em `127.0.0.1`: **LISTENING** (PID 280464)
- `GET /system_stats` respondeu: `comfyui_version: 0.43.2`, `deploy_environment: local-git`, `python_version: 3.11.9`, `pytorch_version: 2.14.0+cu130`
- Observação: o ComfyUI responde, mas **isso NÃO certifica compatibilidade de modelos** nem capacidade de geração pelo ARTIFEX. Nenhuma geração foi executada.

## Ports

| Porta | Estado |
|---|---|
| 8188 (ComfyUI) | LISTENING em 127.0.0.1 |
| 8000 | livre (sem listener) |
| 5173 | livre (sem listener) |

## Git

- `E:\Pemara\artifex` **não é um repositório git** (`fatal: not a git repository`). Fase 00 cria a estrutura; commit/branch não foi feito (não foi solicitado).

## Conclusão

- Frontend (Vite/React/TS) e API (FastAPI) podem ser inicializados em modo de desenvolvimento sem instalar nada novo.
- Rust/Cargo e FFmpeg estão disponíveis, mas a shell Tauri **não** é parte da Fase 00 (fica para depois de frontend/API funcionais).
- Nenhuma instalação, download ou alteração de runtime foi feita.
