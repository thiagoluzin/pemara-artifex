# H3 Image local no ARTIFEX — 24/11/2026

## Instalação e verificação

- ComfyUI 0.45.0, commit `989d93d0d968e704c589ce0146bb18c77f6b50cc`, em `D:/PemaraRuntimes/ComfyUI-ARTIFEX`. O Python 3.11.9, o PyTorch 2.14.0+cu130 e o perfil do MCP pertencem à instalação dedicada. O servidor escutou somente em `127.0.0.1:8196`, com nós parceiros desativados.
- Os jobs foram validados, encaminhados e coletados pelo MCP dessa instalação. Todos os recibos registram a porta 8196 e estado `completed`. O Maestro continuou na 8188 com PID 280464 e o SHA-256 da sua configuração do comfy-cli bateu antes e depois. O servidor de teste encerrou após a última execução.
- A qualificação cobre a bancada local. A integração com o catálogo e o worker de geração do aplicativo ARTIFEX é a etapa prevista no roadmap.

| Arquivo | Bytes | SHA-256 |
|---|---:|---|
| `minimax_h3_image_pruned_w4a8.safetensors` | 12.549.794.530 | `517cc19b85348386f4df7c806dce80d839d0899e7cdaa3e1dbb09de964381dbb` |
| `minimax_h3_image_vae_fp16.safetensors` | 1.168.505.312 | `d80e9c2e5cfc9844869961ff5a58c9a9e52182df6bfb30b26018dd7f348721af` |
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | 15.687.142.551 | `35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6` |

Os dois downloads vieram da revisão `a70325ac34ca5c0c83df578bb5e02237460c1d8d` do Comfy-Org e passaram na verificação por tamanho e hash antes de sair da extensão `.part`. O encoder é um vínculo simbólico para o arquivo existente. [Pesos e revisão](https://huggingface.co/Comfy-Org/MiniMax-H3-Image/tree/a70325ac34ca5c0c83df578bb5e02237460c1d8d) · [Guia oficial](https://docs.comfy.org/tutorials/image/minimax/minimax-h3-image)

## Geração, edição e continuidade

Todos os PNGs foram decodificados e conferidos em **2560 × 1440**. Os fluxos usaram seis passos com Euler, scheduler simple, CFG 1 e denoise 1 no H3 Image base. Foi uma sequência sintética de live action, sem imagem de cliente enviada a serviços externos. Os workflows, recibos, hashes dos PNGs e amostras de recursos estão na [pasta do teste](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema).

| Etapa | Job | Tempo no ComfyUI | VRAM de pico | RAM de pico |
|---|---|---:|---:|---:|
| [Âncora da personagem](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema/01_ancora/a9004852_000.png) | `a9004852-44c9-4f58-88c6-d4b63b618ad8` | 19,54 s | 29,35 GiB | 53,92 GiB |
| [Referência do cenário](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema/02_cenario/d4fcc1ce_000.png) | `d4fcc1ce-2efa-4a4a-aa3f-0ba02816d689` | 3,55 s | 30,17 GiB | 53,88 GiB |
| [Continuação com a personagem como base](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema/03_continuacao/f446b4dc_000.png) | `f446b4dc-7f2a-46d9-ad28-416ef92bccc5` | 21,43 s | 30,90 GiB | 55,48 GiB |
| [Continuação com o cenário como base](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema/04_cenario_fixo/5d1e2f03_000.png) | `5d1e2f03-6def-48e0-98e9-993641a4eca3` | 35,58 s | 30,99 GiB | 90,27 GiB |

Os tempos são os registrados pelo servidor. VRAM e RAM são o uso total amostrado da máquina, com carga externa variável. Na última etapa, o pico amostrado do processo do ARTIFEX foi 22,06 GiB de RAM residente. As sessões tiveram estados diferentes de cache e memória, então os números descrevem as execuções observadas.

### O que funcionou

- A âncora mostrou poros, linhas finas, variação de tom e luz lateral na pele. A primeira edição mudou o olhar e o enquadramento mantendo a semelhança visual, o cabelo grisalho e o remendo da gola. O brilho na testa e na maçã do rosto ainda merece atenção em planos fechados.
- A primeira edição trouxe a porta verde das duas referências. Na segunda edição, o cenário foi a imagem-base e a âncora serviu para rosto, cabelo e figurino. Essa versão preservou a única porta, a janela, a bancada e a caneca nas posições do cenário. A diferença média de pixels RGB com a referência caiu nas três áreas estáticas amostradas, de 54,96 para 16,35 na janela, de 33,60 para 4,74 no painel da porta e de 117,20 para 7,51 na bancada, em escala de 0 a 255. O enquadramento também mudou entre as versões.
- Para um novo plano em continuidade, use como primeira imagem a referência do cenário já no enquadramento do próximo plano. Dê à referência da personagem a função de preservar identidade e roupa. Mantenha as âncoras aprovadas para voltar a elas após cada corte. O teste demonstra continuidade entre quadros estáticos. Movimento, áudio e estabilidade de pele e rosto ao longo de um take ainda precisam de validação em vídeo.

A inspeção visual ocorreu no Codex sobre os PNGs locais. O teste teve escopo local, com métricas calculadas em código. A consulta externa ao Gemini Decision ficou fora desta execução.

## Como reabrir a bancada

Execute o [iniciador do ARTIFEX](D:/PemaraRuntimes/ComfyUI-ARTIFEX/Iniciar-ARTIFEX-ComfyUI.ps1) no PowerShell. A interface fica disponível na porta 8196 enquanto a sessão estiver aberta. O iniciador valida o perfil e o processo dedicado antes de informar que o servidor está pronto.
