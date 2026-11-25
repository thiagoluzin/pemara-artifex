# FastH3-Omni com o LoRA do Willian IA

Em 25/11/2026, o ARTIFEX recebeu a opção **FastH3-Omni · Willian (+ LoRA)** em Cinema. O perfil `h3_omni_willian_v1` usa Ref2VA, aceita uma a três imagens e grava um clipe nativo de 124 quadros a 24 FPS com áudio. O perfil Omni anterior segue selecionável para os pedidos que já o utilizam. [Tutorial do Willian](https://youtu.be/aetuL154-pE?t=810) · [Contrato oficial do Omni](https://huggingface.co/FastVideo/FastH3-Omni-Comfy)

- Difusão FastH3 Omni INT8 ConvRot, encoder Qwen3-VL NVFP4 AWQ, VAE de vídeo INT8 ConvRot e VAE de áudio FP32.
- Oito passos, `res_multistep`, guidance 1, shifts 12 para vídeo e 3 para áudio. O ARTIFEX conserva SageAttention, proteção de quatro grupos e Spectrum.
- LoRA `minimax_h3_turbo_v4_step600_ema_noadaln.safetensors` com força `1.0`, ligado antes do ajuste de sigma. Instalação no ComfyUI dedicado `D:/PemaraRuntimes/ComfyUI-ARTIFEX/models/loras`, com 620.278.400 bytes e SHA-256 `0d9e1da8218780432b12f3651aa02a676fbd261bec05117585abe86997024b06`. Os nomes e as dimensões dos 208 pares do LoRA conferem com o checkpoint INT8. [Arquivo fornecido](https://drive.google.com/file/d/1GELqKyxzwv8J0zucnB8seZipD7xOOdLc/view)

## Verificação

- O ComfyUI 0.45.0 dedicado reconheceu o arquivo e confirmou os nós do grafo. A API publicada retornou o perfil disponível e o LoRA vinculado pelo SHA-256.
- O Edge selecionou o perfil na tela do Cinema, abriu o modo por referência e conferiu a indicação de áudio nativo e o item na lista de LoRAs. O build web publicado usa `index-e99M8he-.js` com SHA-256 `46c1ba9fe22414787599bb5c5a89b9fc048d963232acbaef7a4749c7c365ab14`.
- Passaram 16 testes focados de API, o build TypeScript/Vite, Ruff e a validação dos contratos. A tela de login do domínio respondeu HTTP 200.
- A validação foi feita com a fila ComfyUI vazia. Um primeiro render com avaliação visual e sonora fica pendente.
