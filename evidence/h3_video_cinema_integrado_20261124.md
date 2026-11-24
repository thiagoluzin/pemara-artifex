# ARTIFEX Cinema — verificação ligada à fila local

O fluxo de Vídeo aceita dois quadros do projeto e um take existente opcional. O App Server vincula o pedido e o limite de novas tentativas à autorização do usuário. A API resolve os ativos, e o worker deriva a máscara do movimento e as amostras de fundo. Ao fim de cada render, a fila verifica o take composto antes de disponibilizar a prévia. [Fluxo de Cinema](../docs/07_CINEMA_E_CONTINUIDADE.md#controle-automático-antes-da-prévia) · [Adaptador do worker](../services/api/app/generation/cinema_run.py)

## Resultado com a ceramista

- O ARTIFEX recebeu os dois quadros e o MP4 anterior com SHA-256 `3e8c3ba94c406d5975301f9e8b0273f887ebdb5f2ab09f480d279e44c52027d5`. A conferência baseada nos quadros detectou as pausas e alterações de luz junto à cabeça. O job `7b412c53-2462-4c40-83c2-6a6a27b04b2c` recusou o candidato e enfileirou a nova tentativa sem publicar prévia. [Estado depois da recusa](../storage/h3_video_cinema_integrado_20261124/recusa_app.json)
- O worker enviou a tentativa ao MiniMax H3 FL2VA no ComfyUI `127.0.0.1:8197`, com as referências, SageAttention, quatro grupos e Spectrum. O H3 retornou 124 quadros a 24 fps. A nova saída apresentou desvio de luz e sobreposição de poses durante a virada. O job terminou em `CINEMA_QUALITY_REJECTED` com o orçamento de uma nova tentativa consumido. [Estado final do job](../storage/h3_video_cinema_integrado_20261124/resultado_app.json) · [Grafo executado](../storage/h3_video_cinema_integrado_20261124/workflow_real.json)
- A checagem acrescentada para sobreposição apontou o intervalo de **2,50 a 4,75 s** na tentativa já gerada. Quadros extraídos do H3 nativo mostram a sobreposição na virada. A rechecagem também confirmou o defeito de luz no MP4 anterior. O compositor refinado protege o contorno derivado das âncoras. A política continuou barrando a tentativa, com um desvio de luz residual e a sobreposição. [Rechecagem dos dois candidatos](../storage/h3_video_cinema_integrado_20261124/checagem_final.json) · [Quadros do H3 nativo](../storage/h3_video_cinema_integrado_20261124/h3_nativo_diagnostico.png)

## Ambiente e recursos

O tempo do prompt H3 foi de **91,19 s** no ComfyUI `0.45.0`, PyTorch `2.14.0+cu130` e RTX 5090. Em 89 amostras do dispositivo, a VRAM usada foi de 3.583 MiB no início e 28.231 MiB no pico. A RAM usada no sistema foi de 33,94 a 75,24 GiB. O MCP registrou 30,26 → 5,84 GiB de VRAM livre e 61,09 → 23,77 GiB de RAM livre. A tentativa usou outro recorte, seed e prompt em relação ao ensaio anterior. Os dados dimensionam a execução medida. O ComfyUI de vídeo do teste encerrou ao fim da sessão do MCP. As instâncias de Imago em `8196` e Maestro em `8188` seguiram atendendo. [Amostras](../storage/h3_video_cinema_integrado_20261124/runtime_samples.json) · [Log do H3](../storage/h3_video_cinema_integrado_20261124/runtime_log.json)

## Regressão de ponta a ponta

O teste usa o contrato de Vídeo da aba inicial, o bridge, a ferramenta MCP, a fila SQLite, o adaptador de ComfyUI de teste e FFmpeg real. A primeira entrada tem alteração artificial de luz. O Cinema pede um único retake, retoma o mesmo job após recriar o worker, encurta as pausas e serve o MP4 verificado pela biblioteca. Outro teste comprova a recusa de uma fusão de poses com iluminação estável. [Teste do fluxo inteiro](../services/api/tests/test_cinema_generation.py) · [Testes de verificação](../services/api/tests/test_cinema_review.py)

A validação registrou 44 testes da API aprovados e build TypeScript/Vite concluído. A sessão atualizada foi iniciada com API `8017`, interface `5179` e H3 Vídeo `8197`. O endpoint de capacidades confirmou o Codex e o perfil H3 Vídeo disponíveis. Pela API do app, o job real tem duas tentativas recusadas e zero saídas disponibilizadas. O PID do Maestro e o hash do perfil compartilhado do comfy-cli conferiram com o baseline. [Verificação da sessão](../storage/h3_video_cinema_integrado_20261124/sessao_disponivel.json) · [Projeto de teste no ARTIFEX](http://127.0.0.1:5179/#projetos/d26fae31-ab54-4806-bd53-a3dcca976a5e)

```powershell
python -m pytest services/api/tests -q
npm --prefix apps/web run build
```
