# ARTIFEX Cinema — retake da ceramista em 24/11/2026

O take entregue tem **1088 × 608, 124 quadros a 24 fps e 5,166667 s**, com H.264 NVENC. A geração de vídeo é H3 FL2VA no ComfyUI do ARTIFEX em `127.0.0.1:8196`. O take original e a revisão estão disponíveis para comparação. [Vídeo revisado](../storage/h3_video_continuidade_corrigida_20261124/entrega_final/ARTIFEX_CERAMISTA_T02_CORRIGIDO.mp4) · [Vídeo anterior](../storage/h3_video_continuacao_20261124/tentativa_02/8ae17083_000.mp4)

## Referências e execução

- As duas referências originais foram a abertura com a ceramista à bancada, SHA-256 `fc51389ed38b79920aed26cdd5d306310cbf0374009dee7bb0ef6468b0c4946a`, e o retrato da personagem, SHA-256 `7feec0fdd098e804da67bf51e44bbba1be797ab5aabf8b7cda64d4b0a22b127b`. O H3 Image W4A8 criou uma guia final com o olhar voltado para a caneca usando as duas imagens. A abertura define o cenário da composição. [Proveniência das âncoras](../storage/h3_video_continuidade_corrigida_20261124/ancoras_alinhadas/proveniencia.json)
- Uma passagem FL2VA no quadro inteiro manteve o cenário após a composição e apresentou um traço alaranjado no rosto. A passagem escolhida condicionou o primeiro e o último quadro no mesmo recorte de cabeça e pescoço, amostrado pelo H3 a 832 × 832 para ocupar 384 × 384 no plano. Usou a LoRA H3 Icy Real existente a 1,5, 14 passos, `res_multistep`, seed `42962825`, SageAttention, proteção de quatro grupos e Spectrum. A direção textual descreveu a ação e a luz desejadas. [Grafo do H3](../storage/h3_video_continuidade_corrigida_20261124/fl2va_regiao/workflow_api.json) · [Recibo da geração](../storage/h3_video_continuidade_corrigida_20261124/fl2va_regiao/result.json)
- O worker recolocou o recorte com Lanczos e aplicou a máscara revisada sobre a abertura. A máscara preserva **602.035 dos 661.504 pixels por quadro (91,0%)** na composição antes do H.264. Caneca, janela, porta, bancada e o figurino abaixo da área móvel ficaram nessa região protegida. A composição declara `live_action`. O take de origem era mudo. O worker testou cópia de áudio em mídia de regressão. [Máscara usada](../storage/h3_video_continuidade_corrigida_20261124/ancoras_alinhadas/ceramista_movimento_1088x608.png) · [Recibo da composição](../storage/h3_video_continuidade_corrigida_20261124/entrega_final/composicao.json)

## Revisão do take

O rosto mantém os traços da referência, os cachos e a textura de pele no último quadro. A virada foi revisada quadro a quadro de 1,75 a 2,46 s. O borrão amplo da versão anterior deu lugar a uma breve suavização de detalhe perto de 2,04–2,25 s, durante a rotação. O traço laranja da passagem de quadro inteiro não aparece na passagem escolhida. A luz e o figurino permanecem estáveis na área fixa. Cabelo, pescoço e borda da gola permanecem sujeitos ao movimento gerado. A revisão foi visual a partir de quadros locais e aguarda aprovação artística do proprietário. [Virada quadro a quadro](../storage/h3_video_continuidade_corrigida_20261124/entrega_final/revisao_virada_quadro_a_quadro.png) · [Rosto até o último quadro](../storage/h3_video_continuidade_corrigida_20261124/entrega_final/revisao_rosto.png) · [Cenário](../storage/h3_video_continuidade_corrigida_20261124/entrega_final/revisao_cenario.png)

A mediana da diferença absoluta de RGB entre quadros consecutivos, de 0 a 255, foi medida nos MP4 decodificados. As duas regiões ficaram inteiramente na área protegida da máscara. [Comparação das regiões](../storage/h3_video_continuidade_corrigida_20261124/entrega_final/comparacao_regioes.json)

| Região | Take anterior | Retake |
|---|---:|---:|
| Caneca | 0,9271 | 0,0047 |
| Janela | 0,4325 | 0,0078 |
| Porta | 0,4351 | 0,0121 |
| Bancada | 0,4410 | 0,0071 |

## Capacidade observada no runtime isolado

ComfyUI 0.45.0, PyTorch 2.14.0+cu130, RTX 5090. Os tempos são do log de execução do ComfyUI. Os picos de VRAM são do dispositivo, e a RAM é do sistema. O MCP forneceu o baseline e o estado de RAM e VRAM livres após cada job. [Relatório do job de vídeo](../storage/h3_video_continuidade_corrigida_20261124/fl2va_regiao/runtime_log.json) · [Amostras do job](../storage/h3_video_continuidade_corrigida_20261124/fl2va_regiao/resource_samples.json)

| Job | Tempo | VRAM inicial → pico | RAM usada inicial → pico |
|---|---:|---:|---:|
| H3 Image com duas referências | 30,26 s | 2.945 → 31.644 MiB | 31,53 → 53,98 GiB |
| H3 FL2VA quadro inteiro | 74,93 s | 2.958 → 27.222 MiB | 31,52 → 71,89 GiB |
| H3 FL2VA recorte escolhido | 80,33 s | 2.953 → 28.494 MiB | 32,20 → 72,65 GiB |

No recorte escolhido, o processo registrou pico de 41,98 GiB de RAM. O MCP registrou 30,26 → 6,93 GiB de VRAM livre e 63,49 → 26,39 GiB de RAM livre entre o início e o fim do job. As passagens usaram geometrias e parâmetros diferentes. Os tempos servem para dimensionar a execução observada. O runtime isolado encerrou a sessão do MCP. O Maestro continuou escutando em `127.0.0.1:8188` com PID `280464`, e o SHA-256 da configuração compartilhada do comfy-cli continuou em `60895525e91aba264875f60b8f22b26443bb0a090fdd0ebfe8c3268c294ee895`.

## Implantação em Cinema

O worker local implementa o quadro de abertura como fonte da região fixa e recusa a composição quando a máscara extrapola o recorte. Verifica os hashes das entradas e publica um arquivo novo depois de validar todos os quadros, a duração e o áudio. A escala temporal do MP4 usa valores em que cada quadro cabe exatamente. A biblioteca foi validada com take inteiro e recorte em testes com AAC, além do retake real com NVENC. A chamada pelo fluxo de Cinema pertence à integração do job e dos ativos do projeto na Fase 03. [Worker](../services/worker/cinema_continuity.py) · [Regressões](../services/api/tests/test_cinema_continuity.py) · [Contrato de Cinema](../docs/07_CINEMA_E_CONTINUIDADE.md#continuação-com-câmera-fixa)

```powershell
python services/worker/cinema_continuity.py --take $take --plate $abertura --mask $mascara --out $destino --content-kind live_action --camera fixed --region 360 60 384 384
python -m pytest services/api/tests -q
python -m ruff check services/worker/cinema_continuity.py services/api/tests/test_cinema_continuity.py
```

O MP4 entregue tem SHA-256 `3e8c3ba94c406d5975301f9e8b0273f887ebdb5f2ab09f480d279e44c52027d5`. O FFprobe confirmou início em zero e `63488` unidades de `1/12288 s`, que correspondem a 124 quadros completos. A suíte da API passou em 33 testes.
