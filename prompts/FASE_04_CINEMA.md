# PROMPT — FASE 04: Cinema, takes, timeline

Leia `docs/07_CINEMA_E_CONTINUIDADE.md`, `docs/05_DADOS_E_PROJETOS.md`. Implementar cenas, personagens, referências, takes, versões, revisão e board de projeto. Cada take tem modelo, seed, estilo, refs, LoRAs e recibo imutável. Comparador 2 versões, marcar frame defeituoso, rever, aprovar/rejeitar.

Timeline MVP: faixas vídeo, voz, música, efeitos; arrastar/recortar clips sem modificar mídias originais, salvar estado e exportar usando FFmpeg local. Não reproduzir todos os recursos de Premiere; primeiro export válido de duas mídias fornecidas e um áudio, com hashes/duração. Depois ampliar. Testes de continuidade e timeline. Nenhum render GPU em lote sem autorização.

Crie a aba **Continuação e edição**. Ligue a seleção da timeline à conversa do Codex e às ferramentas MCP para aplicar operações tipadas em uma nova revisão. Teste um corte pedido em linguagem natural e mostre a prévia e a revisão anterior. Quando a continuação precisar de um take novo, use o fluxo de geração da Fase 03 com as referências e permissões do projeto.
