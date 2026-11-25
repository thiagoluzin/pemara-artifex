# Fase 12 — Plano de câmera no Cinema

25/11/2026. Em **Projetos → Estrutura → Câmera 3D**, salve o plano e clique em **Abrir plano no Cinema**. O formulário carrega a cena, o projeto e a orientação inicial do vídeo. Em **Direção textual de câmera**, a opção **Plano salvo na cena** mostra os dados de abertura e encerramento que o Cinema incluirá no pedido ao Codex. [Abrir ARTIFEX](https://artifex.pemaratech.com.br/#projetos)

O criador pode retirar o plano ou escolher um movimento do catálogo. A opção do plano acompanha o projeto de origem. Modos com câmera fixa ou zoom guiado usam os quadros de referência para enquadrar. A conversão do plano em texto é determinística. A qualificação da trajetória física continua pendente por motor.

## Verificações

- `npm --prefix apps/web run build -- --outDir E:/Pemara/artifex/storage/fase_12/release` verificou os tipos e gerou o build. O lint passou com dois avisos anteriores de Fast Refresh. Ruff, o validador de contratos e a conferência dos manuais passaram.
- `python scripts/test_web_windows.py --dist storage/fase_12/release` passou em **23 testes no Edge**. A jornada salvou e reabriu um plano vertical, conferiu os enquadramentos e a retirada da direção ao trocar o destino e inspecionou o pedido ao Codex a 390 px. A resposta da geração veio da fixture. O teste específico passou novamente com as asserções de projeto, orientação e tipo de produção no pedido.
- `python -m pytest -q services/api/tests`, com `PYTHONPATH` apontando para `services/api` e `ARTIFEX_RUN_SONUS_UI=1`, passou em **122 testes**. O Pemara Quality Unify passou no frontend e no build com zero erros e zero avisos.

## Implantação

- O gateway em produção passou a servir `assets/index-DtJa5aFs.js`, SHA-256 `32ca9256bb36fff8e46598805a1de7ed4d01534847e8dc4b71b4e3b331ab0975`. O teste com sessão simulada do Maestro leu o HTML e conferiu os bytes do JavaScript no diretório publicado. Domínio e túnel responderam `200` no login, `401` em projetos sem sessão e `303` para o login ao solicitar o JavaScript sem sessão.
- A API local respondeu `200`, o catálogo informou worker pronto e manteve o perfil FastH3-Omni Willian já publicado. O checkpoint parte do código ativo desse perfil. A implantação trocou o índice do frontend de forma atômica. O índice anterior está em `storage/fase_12/index-before.html` e seus arquivos continuam disponíveis para reversão.
- A jornada desta fase foi validada até o envio do pedido em ambiente de testes. Login com conta real pelo domínio e avaliação de um vídeo gerado a partir do plano permanecem pendentes.
