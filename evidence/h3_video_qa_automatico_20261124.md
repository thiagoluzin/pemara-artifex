# ARTIFEX Cinema — verificação automática de ritmo e cor

O worker recebeu o candidato H3 usado no retake da ceramista e recompôs o mesmo MP4 de SHA-256 `3e8c3ba94c406d5975301f9e8b0273f887ebdb5f2ab09f480d279e44c52027d5`. O controle de qualidade recusou esse hash e gerou um pedido para a próxima tentativa. [Resultado da automação no take](../storage/h3_video_qa_automatico_20261124/resultado_da_automacao.json) · [Pedido gerado pelo worker](../storage/h3_video_qa_automatico_20261124/h3_tentativa_02/pedido_do_worker.json)

## Decisões no take real

- Movimento abaixo do limiar na região da cabeça nos quadros `0–25` e `75–108`. As pausas medem **1,08 s na abertura** e **1,42 s entre 3,13 e 4,54 s**, sobre 24 fps. O plano de corte manteria 88 dos 124 quadros sem mudar o FPS. O worker reteve o MP4 por causa da luz e da cor.
- No reboco à esquerda do cabelo, o brilho chegou a **+4,16** em relação à abertura perto de 4,75 s, na escala de 0 a 255. No batente verde à direita, a diferença de brilho chegou a **−7,56**, com desvio de cor de **+6,29 em Cr** na segunda metade. As amostras e tolerâncias que dispararam a recusa estão no recibo. [Amostras visuais da região](../storage/h3_video_qa_automatico_20261124/diagnostico_luz_e_pausa.png)
- O pedido da próxima tentativa reutiliza as âncoras e pede que o movimento comece antes e que a luz e o balanço de cor do fundo sigam a abertura. O preflight do ComfyUI local do ARTIFEX encontrou nove entradas na fila e um perfil que não carregava SageAttention, a proteção de quatro grupos e Spectrum. O adaptador de bancada preservou o pedido e retornou `waiting_for_retry` antes de submeter o render. A instância do Maestro em `8188` seguiu atendendo e a configuração do comfy-cli manteve o SHA-256 anterior. [Preflight da tentativa](../storage/h3_video_qa_automatico_20261124/h3_tentativa_02/preflight_da_tentativa.json)

## Comportamento validado no worker

Os testes com mídia local exercitam o ciclo inteiro com adaptador de geração de teste. Um candidato com mudança de cor aciona exatamente uma nova tentativa, o candidato seguinte é encurtado nas pausas e a saída é medida de novo antes de ficar disponível. Os testes também cobrem recusa persistente, espera pelo motor e proteção de áudio. O corte guarda os índices dos quadros de origem e usa as mesmas âncoras. [Worker](../services/worker/cinema_review.py) · [Testes](../services/api/tests/test_cinema_review.py)

Os seis testes de Cinema passaram. Na suíte geral, 35 testes passaram e o teste de migrações do workspace encontrou a migração 0003 de geração além das duas esperadas na asserção.

O worker local e o adaptador de bancada estão disponíveis. O contrato de geração do app aceita atualmente `text_to_image`. Cinema precisa chamar o worker na etapa `VERIFYING` do adaptador de vídeo, com as amostras de fundo do plano e o limite de tentativas autorizado. O `COMPLETED` do job só disponibiliza uma prévia após a verificação. [Fluxo de Cinema](../docs/07_CINEMA_E_CONTINUIDADE.md#controle-automático-antes-da-prévia) · [Estados do job](../docs/04_API_E_CONTRATOS.md#máquina-de-estados-de-geração)

```powershell
python -m pytest services/api/tests/test_cinema_review.py services/api/tests/test_cinema_continuity.py -q
python -m ruff check services/worker/cinema_continuity.py services/worker/cinema_review.py services/api/tests/test_cinema_review.py
```
