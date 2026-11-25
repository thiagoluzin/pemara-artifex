# Zoom central guiado no Cinema · 25/11/2026

No Edge, o Cinema recebeu a imagem ampliada da cidade do Imago e o pedido de um zoom contínuo de 1,25×. A interface chamou o Codex App Server com a autorização do host. O MCP do ARTIFEX registrou um único job no H3 Base. A imagem foi classificada como animação. O teste usou o perfil Draft horizontal.

[Abrir o vídeo gerado](cinema_zoom_central.mp4)

## Resultado

O arquivo entregue pela API foi conferido por SHA-256 e pelo ffprobe. A saída é um MP4 H.264 de 1024 × 576, com 124 quadros, 24 fps e duração de 5,17 s. O recibo reabriu na galeria do Edge com o enquadramento solicitado.

O OpenCV encontrou pontos da paisagem com SIFT e ajustou uma transformação de similaridade com RANSAC entre a abertura e cada um dos outros 123 quadros. A escala estimada cresceu em todas as medições. O centro se deslocou no máximo 1,02 px. Cada ajuste teve entre 80 e 305 correspondências aceitas. As medições descrevem o enquadramento global desta cena. Nos quadros intermediários aparecem pontos de luz que o gerador acrescentou à ilustração.

| Quadro | Escala relativa à abertura |
| ---: | ---: |
| 0 | 1,0000× |
| 24 | 1,0467× |
| 60 | 1,1189× |
| 96 | 1,1923× |
| 123 | 1,2499× |

## Implementação e proveniência

O nó nativo ImageScale ajusta por Lanczos a referência ao quadro de saída. ImageCropV2 fornece o recorte central de encerramento, de 819 × 461 a partir de (102, 57) neste teste. O sampler do H3 recebe a abertura e o encerramento por MiniMaxH3ImageToVideo. O controle aparece para o H3 Base com uma âncora e depende da disponibilidade dos nós e dos modelos no runtime dedicado. A interface também mostra uma prévia das duas guias. [Documentação oficial do fluxo multiquadros do H3](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)

| Registro | Valor |
| --- | --- |
| Job | `952b0c73-4e6b-4680-ad78-6459c61f7889` |
| Ativo de origem | `639f33a8-e215-4eb7-a433-9e6568edd813` |
| Ativo de saída | `e4281c07-cd4c-4706-a988-22190f1cb01d` |
| SHA-256 do vídeo | `929e381684483a3b6de8cb8b5ed3406296c356d4b60183770f2a70b316a3d9e3` |
| Hash do workflow | `13dd18f58d6f5e3bb6af06279f1694866c967988cd76cc7517d2466bf993a2bf` |
| Seed | `270908259851582` |

Na RTX 5090 com ComfyUI 0.45.0 e PyTorch 2.14.0+cu130, o recibo marcou 1,18 s de espera e 61,01 s de execução. As leituras do MCP no runtime de vídeo mostraram VRAM livre de 30,08 GiB antes e 5,77 GiB depois. A RAM livre passou de 62,18 para 47,35 GiB. São leituras instantâneas em máquina compartilhada. O pico de memória ficou sem medição.

O teste de contrato verifica as conexões das duas guias nas orientações horizontal e vertical, a incompatibilidade com outros motores e a compatibilidade dos pedidos anteriores. O teste de geração real cobre a orientação horizontal. A aprovação artística segue com o proprietário.

`python -m pytest services/api/tests -q --disable-warnings --tb=short` concluiu com 104 testes aprovados e um pulado. A suíte isolada de interface no Edge passou nos 16 testes. `npm --prefix apps/web run build` passou e o lint terminou com zero erros e dois avisos já existentes de Fast Refresh.
