# Johnny Cage × Scorpion — Floresta ao amanhecer

Projeto ARTIFEX `5e2da040-2087-4d0d-8e42-ca97135c5c30`, cena `33165690-f3fd-4bf7-b33b-5b448e995879`. Os pedidos passaram por Codex App Server e worker local. O usuário escolheu manter a revisão local.

| Material | Motor | Job | Fila / execução | RAM livre antes / após (GiB) | VRAM livre antes / após (GiB) |
|---|---|---|---:|---:|---:|
| Âncora de elenco e locação | Qwen Image 2.1 | 9fa77299-ad0a-4135-bb91-6c02ae50b3b3 | 28,3 / 27,7 s | 42,6 / 57,6 | 28,0 / 15,6 |
| Shadow Kick | MiniMax H3 Base Master | 94a21acc-1be1-4325-9eeb-99c3209fb931 | 8,8 / 172,3 s | 57,6 / 22,2 | 30,1 / 9,5 |
| Scorpion zonzo | MiniMax H3 Base Master | 99908ab9-a859-4be5-876c-40c44bfc79a9 | 35,4 / 167,6 s | 22,1 / 23,0 | 9,5 / 9,5 |
| Fatality de Cage | MiniMax H3 Base Master | bb5482b1-dd6c-4970-8def-656d0801458c | 34,5 / 170,0 s | 23,0 / 23,0 | 9,5 / 9,5 |

Medições pontuais pelo MCP, RTX 5090, ComfyUI 0.45.0 e PyTorch 2.14.0+cu130. O worker aguardou recursos e os caches ociosos das instâncias dedicadas foram descarregados. Os três vídeos classificados como `live_action` têm 124 quadros, 1344 × 768 e 24 fps.

O take 2 abre com uma âncora derivada do quadro 83 do take 1. O take 3 parte do quadro 122 do take 2 e utiliza uma segunda guia composta localmente a partir da âncora e dos figurinos dos vídeos. Na revisão visual, Cage acerta o chute com rastro verde, Scorpion perde a base, Cage se aproxima e separa o torso. O contato do chute é prolongado e o peso do torso nos braços é menos convincente que a queda das pernas. O corte termina antes da acomodação dos corpos à guia final.

A montagem usa 320 quadros a 24 fps e preserva a geometria nativa. Os descartes constam em `storage/dev/cage_scorpion_amanhecer/cortes.json`. Ambiente e efeitos estéreo foram sintetizados e sincronizados localmente para a montagem. H.264 e AAC decodificados integralmente pelo FFmpeg. O arquivo tem SHA-256 `6bfc5c5fb50fb698aac8c26b1a28910d91d77ef9f7137562758824bbd9b105bb`.

No Maestro, o projeto `artifex_cage_scorpion_amanhecer_20261124` contém três takes e a montagem candidata. Os quatro arquivos retornaram os bytes esperados e suportaram leitura parcial e reprodução no Edge pelo Studio local. O portal remoto apresentou o login. O catálogo marcou a candidata disponível para revisão humana.
