# Cage × Scorpion — segunda versão com H3 Imagem

Projeto ARTIFEX `5e2da040-2087-4d0d-8e42-ca97135c5c30`, cena `4cbc93cd-c336-4712-b6c9-7ee67e4b5492`. O Maestro contém as duas âncoras originais e os três takes da versão H3 no projeto `artifex_cage_scorpion_amanhecer_h3_v2`.

| Material | ID do job | Seed | Passos | Resolução | Execução | VRAM livre antes / depois (GiB) | RAM livre antes / depois (GiB) |
|---|---|---:|---:|---:|---:|---|---|
| H3 Imagem | b33259e5-2033-44b8-a918-3de44968847d | 42946485361081 | 6 | 2560 × 1440 | 21.1 s | 30.1 / 2.4 | 22.9 / 41.6 |
| Shadow Kick | ec1f9d35-9a3a-4960-8e0a-f1d2bb3dadd2 | 29864645295013 | 20 | 1344 × 768 | 169.0 s | 28.7 / 9.5 | 41.7 / 22.3 |
| Scorpion zonzo | 83363195-7c56-4746-8a61-4d7e4d147901 | 19915949762712 | 20 | 1344 × 768 | 167.6 s | 9.5 / 9.5 | 22.0 / 22.1 |
| Fatality de Cage | c4599aea-cd95-4aa4-8be1-6c7473ce510b | 182824470268951 | 20 | 1344 × 768 | 173.5 s | 9.5 / 9.5 | 22.7 / 22.8 |

Os hashes dos quatro workflows reconstituídos coincidem com os recibos. O ARTIFEX atribuiu novas seeds. A versão anterior usou a âncora Qwen em 1280 × 720. Esta conserva a saída de 2560 × 1440 do H3 Imagem. Os prompts de abertura e dos três takes são idênticos entre versões.

A linha de montagem usa os intervalos nativos do arquivo `cortes.json` e o som foi sincronizado para estes movimentos. O guia de encerramento foi composto localmente com os novos figurinos. O Edge reproduziu os arquivos do Studio local e o portal remoto respondeu com login. A revisão humana permanece pendente.

Montagem de 12.083 s, 1344 × 768, 24 fps, H.264/AAC. SHA-256 `bd2cbc72f3555ec85c7fd00b8fda0d38a1c7714e8c4e1530f9409635977afbae`. Os dois PNGs e os quatro MP4 foram conferidos contra os bytes servidos pelo Maestro.

Ambiente RTX 5090, ComfyUI 0.45.0. O Imago aguardou a liberação de memória e o Cinema dedicado ocioso foi restaurado antes dos renders de vídeo. Medições de memória pontuais pelo MCP.

## Retorno do proprietário sobre as duas versões

O proprietário avaliou negativamente os dois resultados. Na comparação local do take 1, a perna permanece estendida entre os quadros 34 e 56 da V1 e entre 22 e 45 da V2. O pé de apoio fica sob Cage durante boa parte do contato. O rastro sai da perna enquanto o tronco avança pouco. No take 3 da V2, entre os quadros 45 e 78, o torso fica à altura da cabeça de Cage enquanto as pernas caem. Falta uma mudança convincente de postura de Cage ao receber o peso. Os quadros são amostras visuais e os intervalos descritos pertencem aos takes nativos.
