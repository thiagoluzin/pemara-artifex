# Fase 09 — Qualificação técnica dos controles do Cinema

25/11/2026. Implantação no [Cinema do ARTIFEX](https://artifex.pemaratech.com.br/#cinema), sobre o checkpoint `553778a` da Fase 08. A matriz abaixo descreve a leitura das entradas do ComfyUI local e os vídeos que já têm recibo.

| Motor ou perfil | Entradas confirmadas | Vídeo conferido nesta fase |
| --- | --- | --- |
| FastH3 8-Step V2 | Texto | Consultas de prontidão preservadas |
| MiniMax H3 Base | Texto, uma âncora, par de âncoras e 1 a 3 referências. Zoom guiado de 1,25× com uma âncora. | Zoom horizontal Draft em 1024 × 576 e 24 fps. SHA-256 `929e381684483a3b6de8cb8b5ed3406296c356d4b60183770f2a70b316a3d9e3`. [Evidência do zoom](cinema_zoom_central.md) |
| FastH3-Omni | 1 a 3 referências | Prontidão e portas do grafo nesta fase |
| Pika Flex | Texto, uma âncora, par de âncoras e 1 a 3 referências. Adaptador específico de cada modo. | Íris com duas referências na ordem registrada, 1024 × 576 e 24 fps. SHA-256 `7558196e46c050dbf99556c850019191757da71afbcf86582ef00f758110bf61`. [Projeto de Íris](https://artifex.pemaratech.com.br/#projetos/ee8bae01-b86c-4d52-b4db-f3a06a84edf7) |
| MiniMax H3 Ref2VA · Coreografia | Quatro imagens em posições da timeline | Prontidão e portas do grafo nesta fase |

## Contrato e conferência

- O catálogo antes testava o modo de referência com uma imagem. Agora valida o contrato `COMFY_AUTOGROW_V3` reportado pelo nó, incluindo prefixo, tipo de imagem e limites. A UI mostra as quantidades aceitas. A API e o worker rejeitam combos divergentes. A Coreografia continua usando suas quatro guias, com uma entrada no grupo de referências e portas específicas para as guias. [Implementação oficial de entradas Autogrow do ComfyUI](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_edit_model.py)
- No Pika, o catálogo local conferiu `pika_h3_flex_fl2va_v1_bf16.safetensors` com SHA-256 `cc5453aeecd6189468409003fe4cf1b57e52ff3a830a0a154b87decbe07358b7` em `first`, e `pika_h3_flex_ref2va_v1_bf16.safetensors` com `de3745ceb7d8d5c20898dd8fa3a05f1c0b00089ccd55297b2a8bab95c766b0e0` em `reference`. Os arquivos vinculados mostram o início do hash no painel de compatibilidade do modo. A LoRA da outra família continua indisponível nesse perfil.
- Os hashes dos dois MP4 citados conferiram com o catálogo e os respectivos recibos. A verificação desta fase usou a leitura do runtime e dos artefatos existentes. A avaliação visual do take de Íris permanece com o proprietário.

## Testes e implantação

- `python -m ruff check services/api tests`, `npm --prefix apps/web run build` e o validador de contratos passaram. ESLint retornou dois avisos de Fast Refresh já registrados na Fase 08. O build passou no Pemara Quality Unify com zero erros e zero avisos.
- `python scripts/test_web_windows.py --dist storage/fase_09/dist` executou 21 testes no Edge. O teste novo verifica o seletor com um runtime simulado limitado a duas referências. `python -m pytest -q services/api/tests`, com `ARTIFEX_RUN_SONUS_UI=1`, executou 116 testes. A suíte da API verifica três referências rejeitadas nesse cenário, prefixo incompatível, quatro guias na Coreografia, zoom restrito e bloqueio de LoRA com hash diferente.
- A API e o worker foram atualizados com a fila do ARTIFEX ociosa. Vite, gateway, Maestro e os dois processos ComfyUI preservaram suas identidades. O domínio respondeu `200` no login e `401` na consulta anônima ao catálogo. A API local confirmou `workerReady` e retornou as capacidades da tabela. O teste autenticado da interface foi executado em ambiente isolado.
- O build publicado usa `index-BQoTDihX.js`, SHA-256 `47883dead7ac3aba888d7131629d4576637381dda30846321fce28340abcb534`. O índice anterior está em `storage/fase_09/index-before.html`. As consultas posteriores confirmaram a montagem de Nilo na revisão 4 com o take aprovado.
