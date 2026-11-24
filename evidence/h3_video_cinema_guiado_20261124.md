# ARTIFEX Cinema — piloto guiado da ceramista

O piloto usa a abertura e o encerramento anteriores e a pose única extraída do quadro 52 do take existente. O Cinema encaixa a pose no quadro 87 do retake, a 3,625 s. O MCP validou os três guias e os nós da instalação local `127.0.0.1:8197`. O perfil usa Ref2VA, SageAttention com proteção de quatro grupos e Spectrum. [Proveniência](../storage/h3_video_cinema_guiado_20261124/proveniencia.json) · [Grafo validado](../storage/h3_video_cinema_guiado_20261124/workflow_aprovado.json) · [Validação MCP](../storage/h3_video_cinema_guiado_20261124/preflight_workflow.json)

## Proteção de fundo em material real

O compositor do Cinema reprocessou dois candidatos nativos existentes em condições iguais, com cenário fixo, Lanczos, H.264 NVENC e 24 fps. A comparação alternou a máscara estática e a proteção quadro a quadro, preservando cada fonte e guardando os recibos. [Comparação A/B](../storage/h3_video_cinema_guiado_20261124/comparacao_protecao_local.json)

| Candidato | Desvios com máscara estática | Desvios com proteção quadro a quadro | Sobreposição de poses |
|---|---:|---:|---|
| Claridade acima do cabelo | 27 | 0 | Ausente na checagem |
| Retake rejeitado anteriormente | 1 | 0 | Presente de 2,50 a 4,75 s, ainda retido |

A amostra acima do cabelo, em 4,75 s, passou de +4,293 para −0,812 pontos de luma em relação à abertura. No primeiro candidato, a proteção verificou de 620.393 a 620.427 pixels de fundo por quadro na composição antes da codificação. O MP4 de diagnóstico tem a saída exata da comparação A/B, com SHA-256 `a55b2be6c4fce4f17a7510427e9a4d8b24deb5ba658bdef7a05fe9f90ca300d4`. [Vídeo do diagnóstico](../storage/h3_video_cinema_guiado_20261124/DIAGNOSTICO_FUNDO_CERAMISTA.mp4)

## Verificação do produto

O teste do App Server chegou pela autorização de vídeo, conferiu a recusa, enfileirou a nova tentativa com H3 Ref2VA e verificou a saída em uma instância simulada do ComfyUI. O teste de composição verificou que a máscara libera uma área ocupada pelo sujeito e a recompõe quando ele se desloca. A suíte final da API passou em 55 testes. O build web passou.

## Resultado da tentativa guiada

O job `d44ebd0a-404d-4970-bb6a-4820ae950561` reteve a origem por claridade e enviou a tentativa autorizada ao ComfyUI dedicado em `8197`. O resultado conservou a duração de 124 quadros a 24 fps. O Cinema registrou 17 ocorrências de desvio de brilho ou cor e terminou em `CINEMA_QUALITY_REJECTED`, com a prévia retida. [Recibo do job](../storage/h3_video_cinema_guiado_20261124/resultado.json) · [Grafo efetivamente executado](../storage/h3_video_cinema_guiado_20261124/workflow_executado.json)

No candidato composto de SHA-256 `e862be6cf09231ac6f186f9853b264499d096fbcf3357e940e6d21629a50c01d`, parte do cenário foi recriada na região do rosto nos primeiros dois segundos. Depois aparece uma dissolução para a pose do retrato, que se estabiliza perto de 3,4 s. A passagem falhou na continuidade de rosto, enquadramento e luz ao longo do take. [Quadros do take retido](../storage/h3_video_cinema_guiado_20261124/virada_guiada_retida.png)

O validador ganhou uma conferência explícita da abertura guiada. Na revalidação desse mesmo hash, a diferença estrutural foi registrada nos quadros 0 a 5 e o pedido passou a exigir a composição, posição e escala da referência de abertura. A mesma checagem preservou o diagnóstico de proteção de fundo. O orçamento do piloto encerrou com uma única geração guiada. [Revalidação da abertura](../storage/h3_video_cinema_guiado_20261124/revalidacao_abertura.json)

## Medição do ComfyUI

Na RTX 5090 com ComfyUI 0.45.0, o runtime registrou 121,82 s de execução. As amostras durante o job registraram pico de 28.858 MiB de VRAM no dispositivo, 91,22 GiB de RAM do sistema e 41,81 GiB de RAM do processo isolado. O job esperou 13 min 13 s pela admissão de RAM e VRAM. A medição usa a saída do processo da sessão `8197`, a amostragem local e os snapshots do MCP. As condições deste perfil diferem do FL2VA anterior. [Medição](../storage/h3_video_cinema_guiado_20261124/medicao_performance.json) · [Recursos finais via MCP](../storage/h3_video_cinema_guiado_20261124/runtime_after.json)
