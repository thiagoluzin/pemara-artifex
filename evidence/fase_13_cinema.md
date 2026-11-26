# Fase 13 — Continuação dentro do Cinema

26/11/2026. **Cinema** reúne criação e resultados do destino selecionado. A interface desktop mostra pedido e vídeos lado a lado. Em telas estreitas, **Ver resultados** posiciona a página na lista. A Home conserva os cartões Cinema, Imago, Sonus e Musica. [Abrir Cinema](https://artifex.pemaratech.com.br/#cinema)

**Continuar do último quadro** extrai e registra a imagem no destino de origem. **Usar quadro exibido** oferece outro ponto após pausar ou avançar o player. O Cinema prepara o modo de âncora inicial, conserva a orientação registrada e volta o foco ao pedido. O tipo de produção registrado é preenchido quando existe. Motores sem suporte a âncora inicial oferecem a escolha de um motor compatível. O próximo vídeo tem pedido e resultado próprios. [Fluxo no manual](../docs/07_CINEMA_E_CONTINUIDADE.md#gerar-assistir-e-continuar-no-cinema)

## Verificação

- O build TypeScript/Vite, o validador de contratos, os manuais e Ruff passaram. O lint web manteve dois avisos anteriores de Fast Refresh. O Pemara Quality Unify validou o build com zero erros e zero avisos.
- Passaram **24 testes no Edge**. A jornada conferiu os quatro cartões, enviou um pedido, observou a fila, reproduziu um MP4 de teste, preparou a continuação com o último quadro ou o quadro exibido e conferiu o segundo pedido no mesmo endereço. Também verificou acesso a **Resultados** por teclado a 390 px. O teste usou App Server simulado e FFmpeg local.
- Passaram **122 testes da API** com `ARTIFEX_RUN_SONUS_UI=1`, incluindo extração de quadro, geração e gateway web.

## Implantação

- O gateway passou a apontar para `assets/index-CDxGqnu1.js`, SHA-256 `4d658e8c5e2c2e989e8d785bb79226d9a95d6f2e4b97a05c58134d8f19d4f38f`. O teste autenticado com sessão simulada do Maestro leu o HTML e verificou os bytes do JavaScript. O domínio retornou `200` no login, `401` para projetos sem sessão e `303` para o login ao solicitar o JavaScript sem sessão.
- A API local respondeu `200` e o catálogo confirmou o worker pronto. MiniMax H3 Base e Pika Flex informaram suporte a âncora inicial. O índice anterior está em `storage/fase_13_cinema/index-before.html` para reversão do frontend.
- A jornada foi verificada em navegador e com reprodução real de mídia de teste. O aceite com conta real e um render de continuação na RTX 5090 ficam pendentes.
