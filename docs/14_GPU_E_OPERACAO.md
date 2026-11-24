# 14 — GPU, VRAM, Inkling 2 Mini e operações Windows

## Ambiente-alvo conhecido

PC principal com **NVIDIA RTX 5090 32 GB, Ryzen 9 7900X3D e 96 GB RAM**. Confirmar com inventário local no início do projeto; não codificar hardware fixo. ComfyUI, modelos, pesos e arquivos principais do Maestro permanecem onde já estão.

## Inkling 2 Mini

Fonte original: https://thinkingmachines.ai/model-card/inkling-2-mini/ e https://thinkingmachines.ai/news/inkling-2-mini/ (lançamento 20/11/2026). Pesos distribuídos ~20 GB (NVFP4/MXFP8); modelos GGUF quantizados podem variar memória. VRAM da inferência ainda inclui KV cache/overhead. **O fato de caber na 5090 não significa que o H3 caberá simultaneamente.**

## Política de scheduler

- Início do job: medir VRAM total, livre e reservada + ComfyUI queue/history + processo proprietário. Se inspeção falhar, não descarregar nada.
- Se Inkling estiver ativo em codificação, novo job pesado de vídeo só entra após aviso/ação do operador ou quando houver capacidade livre comprovada.
- Um lease persistente com `jobId`, owner, pid, heartbeat, child ownership, model, VRAM budget estimado e timeouts; lock cross-process.
- Se o processo do worker cair: reconciliar estado do ComfyUI antes de repetir.
- Nunca matar pelo nome `python.exe`, `ollama.exe`, `comfyui.exe` nem por PID sem provar ownership.
- ComfyUI deve ficar em 127.0.0.1; prompts ativos não são interrompidos por lançamento de LLM local.
- Usuário escolhe modo `Prioridade do editor` ou `Prioridade de render` com explicação e autorização explícita.

## Capacidade real vs estimativa

O primeiro perfil Imago usa admissão de 28 GiB de VRAM livre e 32 GiB de RAM disponível antes de iniciar um prompt. O valor de VRAM é uma margem operacional baseada na bancada H3 Image local. O worker lê a fila no runtime dedicado, guarda um lease exclusivo na raiz de dados e usa o `jobId` como `prompt_id`. Uma resposta de submissão perdida leva à reconciliação por esse identificador. O worker mantém o job em `WAITING_FOR_RESOURCES` enquanto houver fila ativa ou memória insuficiente.

- VRAM estimada por motor vem de benchmark local registrado. Sem dados, classificar `unknown` e exigir preflight/smoke.
- Duração e resolução do render não implicam capacidade do modelo. Cine visual "1080p" pode ser 720p nativo + upscale; UI deve explicar.
- O arquivo de vídeo recebe hash, ffprobe, duração, fps e tipo real.

## Paths e isolamento

- `ARTIFEX_ROOT` configurável, sugerido `E:\Pemara\artifex`.
- `ARTIFEX_DATA` configurável; perfil e mídia fora do repositório Git. Separar caches temporários.
- Runtimes DEV no diretório próprio. Nunca `pip install -U` na instalação Python/ComfyUI do Maestro.
- Tauri sidecar bundle só quando projeto estável; usar PyInstaller/embalagem de Python isolada, no ambiente build, conforme docs Tauri.

## Telemetria de operação

- Status de GPU/fila em Recursos, não na Home; logs concisos sem dados privados; status `Idle`, `Ready`, `Busy`, `Insufficient VRAM`, `Unknown`, `Error` e timestamp de leitura.
- Picos de VRAM e tempo de inferência por engine são métricas, mas não ficam visíveis para novatos salvo tooltip.
- Configurações e modelo ativo devem suportar restauração e rollback.
