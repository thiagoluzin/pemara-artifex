# ARTIFEX Cinema — revisão de ritmo, luz e correções

## Resultado nos arquivos da ceramista

O worker comparou os dois candidatos existentes com as mesmas âncoras. A rodada de validação usou os arquivos locais e registrou os pedidos de correção que o Cinema produziria. [Recibo de revalidação](../storage/h3_video_cinema_integrado_20261124/revalidacao_controle_refinado.json)

- O composto `3e8c3ba94c406d5975301f9e8b0273f887ebdb5f2ab09f480d279e44c52027d5` foi recusado por desvios de brilho. A amostra acima da cabeça registrou um aumento de 4,293 pontos de luma perto de 4,75 s. O pedido também inclui esse intervalo de 4,71 a 4,83 s quando outras amostras da região apresentam escurecimento.
- O retake H3 `c4fa17af6da958cdae56e198f3d3600a48df692a72e30a7ba56425a9a0de542b` foi retido. A conferência marcou sobreposição de poses entre 2,50 e 4,75 s e pediu uma única pose em cada quadro com transição física contínua.
- No teste controlado, o deslocamento progressivo de 17 pixels em três segundos foi preservado. Um deslocamento de dois pixels foi marcado como inconclusivo. O teste de integração da fila verifica a recusa, o texto enviado na única tentativa adicional autorizada e o modo que preserva pausas planejadas.

## Relatos e documentação técnica

- O autor do Infinite Continuation Suite relata detectar o fim utilizável do take antes de congelamento ou oscilação de brilho e usar esse mesmo quadro para iniciar a continuação. O método se aplica à passagem entre takes. [Projeto Infinite Continuation Suite](https://github.com/HerrgottMargott/Herrgotts-H3-Infinite-Continuation-Suite)
- Um autor de workflow H3 relata usar vídeo-guia para conduzir movimento. O ComfyUI também documenta referências temporais intermediárias no perfil H3 Ref2VA. Um quadro intermediário na virada é uma hipótese a validar neste take. [Relato no r/comfyui](https://www.reddit.com/r/comfyui/comments/1y2whvb/updated_my_subjectenvironment_showcase_workflow/) · [Guia H3 multiframe do ComfyUI](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)
- O projeto Motion Director relata reprocessar segmentos individualmente e reaproveitar referências. A fila do ARTIFEX já registra a recusa e o pedido antes da eventual nova geração, com o limite definido na autorização inicial. [Guia do Motion Director](https://github.com/DerKodex-Repo-Curator/ComfyUI-MiniMax-H3-Motion-Director_Improved/blob/main/docs/USER_GUIDE.md) · [Rotas do servidor ComfyUI](https://docs.comfy.org/development/comfyui-server/comms_routes)

## Verificações

A suíte da API registrou 48 testes aprovados, incluindo os de Cinema. A asserção de migrações do workspace falhou porque esperava as versões 1 a 3 e o checkout já inclui a versão 4 da timeline. O build web, o Ruff, a validação dos schemas e a verificação de mudanças passaram. A sessão de prévia aberta ainda carrega o backend anterior.

```powershell
python -m pytest services/api/tests -q
python -m ruff check services/worker/cinema_review.py services/api/app/generation services/api/tests/test_cinema_review.py services/api/tests/test_cinema_generation.py
npm --prefix apps/web run build
git -c core.safecrlf=false diff --check
```

[Fluxo de controle automático](../docs/07_CINEMA_E_CONTINUIDADE.md#controle-automático-antes-da-prévia) · [Testes de revisão](../services/api/tests/test_cinema_review.py) · [Teste do job Cinema](../services/api/tests/test_cinema_generation.py)
