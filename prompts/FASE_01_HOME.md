# PROMPT — FASE 01: Pedidos em linguagem natural

Leia `docs/03_UX_E_DESIGN_SYSTEM.md` e `docs/09_CODEX_MCP.md`. A Home tem três entradas de contexto e um único campo de pedido. Implemente o transporte da conversa pelo Codex App Server com estado de sessão, resposta, erro e cancelamento. Avançado fica recolhido.

- Cinema, Imago e Sonus oferecem exemplos e preferências opcionais. O pedido continua em linguagem natural. Duração, formato, estilo e referências ficam em Avançado quando suportados.
- O bridge usa a sessão do usuário e transporta a conversa. A criação do primeiro job autorizado pertence à Fase 03.
- Renderizar disponibilidade do App Server separada da prontidão dos motores. Preservar rascunho em falhas de conexão.
- Vitrine de imagens com miniaturas somente de assets do projeto ou fixtures DEMO com identificação, nunca usar mídia externa não licenciada.

Validar transporte com fixture, respostas incrementais, cancelamento, teclado, layout em 1440x900 e 390x844 e regressão da API. Registrar o teste com a instalação local do App Server e a autorização disponível. Salvar `evidence/fase_01.md`.
