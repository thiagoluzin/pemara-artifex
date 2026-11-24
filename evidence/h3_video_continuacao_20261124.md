# ARTIFEX — teste de continuidade no H3 de vídeo em 24/11/2026

## Take

[MP4 gerado](E:/Pemara/artifex/storage/h3_video_continuacao_20261124/tentativa_02/8ae17083_000.mp4). H.264, 1088 × 608, 124 quadros decodificados a 24 fps, 5,166667 s. O take visual foi gerado a partir de referências estáticas e saiu sem faixa de áudio. O arquivo tem SHA-256 `337e2c7adc532646a04bfd27b2eeffdf21ca0c40e3253ceb6b1fde5e3de4ec80`.

O MiniMax H3 Ref2VA Base INT8 ConvRot usou o [quadro de cenário corrigido](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema/04_cenario_fixo/5d1e2f03_000.png) como referência de composição e guia do quadro zero. O [close original](E:/Pemara/artifex/storage/h3_image_local_20261124/cinema/01_ancora/a9004852_000.png) entrou como referência de identidade, recortado no grafo para incluir rosto, cabelo e gola. O movimento pedido foi olhar para a porta e voltar os olhos para a caneca, com câmera parada e luz constante. Tipo declarado `live_action`. Perfil H3 Production de 10 passos com RES Multistep, seed 42962824 e H3 Icy Real pré-existente a 1,5. O MP4 é a saída nativa do workflow.

## Revisão visual

Os 124 quadros foram decodificados por FFmpeg. A inspeção visual no Codex usou amostras da [cena inteira](E:/Pemara/artifex/storage/h3_video_continuacao_20261124/tentativa_02/revisao_cenario.png), do [rosto ao longo do take](E:/Pemara/artifex/storage/h3_video_continuacao_20261124/tentativa_02/revisao_rosto.png) e da [transição entre 1,29 e 1,63 s](E:/Pemara/artifex/storage/h3_video_continuacao_20261124/tentativa_02/revisao_transicao.png). Os índices de quadro são de base zero. A mídia ficou na bancada local.

| Janela examinada | Observação |
|---|---|
| 0 a 1,0 s | Perfil reconhecível, cabelo e figurino próximos à referência. Linhas finas e textura da pele visíveis. A porta e a bancada mantêm o desenho do quadro de abertura. |
| 1,42 a 1,83 s | Na virada, o rosto perde definição e muda de ângulo com aspecto de dissolvência. Cerca de 1,50 s, a caneca tem contornos sobrepostos e a janela exibe uma imagem fantasma. A cena escurece. |
| 2,0 a 5,125 s | A personagem continua reconhecível e veste a mesma jaqueta e camiseta, com o remendo visível em amostras. Porta, bancada e janela seguem reconhecíveis. A pele fica mais lisa e o brilho mais difuso. A luz termina visivelmente mais baixa. |

Em uma área fixa do painel da porta (x 826–1019, y 140–399), o nível médio de luma derivado do RGB caiu de 45,90 no quadro 0 para 33,07 no quadro 36 e 23,65 no quadro 123, na escala de 0 a 255. Isso confirma a mudança de brilho na região estática durante o take. O teste mostra **continuidade parcial**, com o figurino mais estável que a iluminação, a nitidez do rosto e a textura da pele. O teste único deixa a causa da dissolvência em aberto.

## Execução isolada e medições

- ComfyUI 0.45.0 em `127.0.0.1:8196`, PyTorch 2.14.0+cu130, RTX 5090, perfil MCP próprio. Os pesos do H3 e VAEs existentes foram vinculados ao ambiente do ARTIFEX. O grafo usa SageAttention, a proteção de quatro grupos e Spectrum.
- O primeiro job `d603d6cc-65d2-44a6-a801-c6575fc0deab` parou por incompatibilidade na projeção final do Spectrum. A cópia isolada recebeu o módulo corrigido da versão 0.2.30, commit assinado `7df883bb2361b7884ad789e97effd1dc37c8963a`, verificado por hash. O [workflow da tentativa concluída](E:/Pemara/artifex/storage/h3_video_continuacao_20261124/tentativa_02/workflow_api.json) tem o mesmo SHA-256 da primeira tentativa. [Correção oficial](https://github.com/xmarre/ComfyUI-Spectrum-MiniMax-H3/releases/tag/v0.2.30)
- O job `8ae17083-c5c4-4660-ba2f-0201616b5e91` concluiu na porta 8196. Tempo de servidor de 80,62 s. Pico amostrado de 26,86 GiB de VRAM e 72,94 GiB de RAM no sistema. Pico de 41,94 GiB de RAM residente do processo do ARTIFEX. A VRAM livre informada pelo MCP foi de 30,26 GiB antes e 6,33 GiB após o job, ainda com o runtime aberto. O total de memória da máquina inclui a carga dos demais processos.
- A instância do ARTIFEX encerrou após exportar o MP4. Depois do teste, o Maestro continuou na 8188 com PID 280464 e o mesmo SHA-256 da configuração. Os [recibos das duas tentativas](E:/Pemara/artifex/storage/h3_video_continuacao_20261124) preservam o erro, os hashes, as referências e as amostras.
