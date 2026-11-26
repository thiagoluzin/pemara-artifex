# Fase 14 — Prévia de sequência no Cinema

26/11/2026. Em **Cinema → Resultados**, clique em **Adicionar à sequência** nos vídeos que quer conferir. **Prévia da sequência** permite mover, abrir ou remover cada clipe. **Reproduzir sequência** começa pelo primeiro e avança no mesmo player. [Abrir Cinema](https://artifex.pemaratech.com.br/#cinema)

A ordem é escolhida pelo criador e fica guardada por destino na aba do navegador, inclusive após recarregar. O player usa as mídias já verificadas e os endpoints existentes. Para uma montagem persistente ou exportada, use **Continuação e edição** no projeto.

## Verificação

- Passaram **25 testes no Edge**. O novo teste selecionou dois resultados, inverteu a ordem, reproduziu ambos até o fim, recarregou, alternou o destino e retirou um clipe a 390 px. O teste usou mídias de FFmpeg local e manteve o endereço do Cinema.
- Passaram **3 testes focados da API**, além do build TypeScript/Vite, Ruff, validação de contratos e conferência dos manuais. O lint web registrou os dois avisos anteriores de Fast Refresh. O Pemara Quality Unify verificou o build com zero erros e zero avisos.

## Implantação

- O índice publicado aponta para `assets/index-B7XgPB5G.js`, SHA-256 `6da96ac12a660a965f90aee6264f9f818f5936d7fc06f4b598658c06d799ebc3`. O teste com sessão simulada do Maestro conferiu os bytes publicados. O domínio respondeu `200` no login, `401` em projetos sem sessão e `303` ao pedir o JavaScript sem sessão.
- A API local respondeu `200` e a fila confirmou o worker pronto. O índice anterior fica em `storage/fase_14_cinema/index-before.html` para reversão. Esta fase usa reprodução de clipes existentes. O primeiro render de continuação pela RTX 5090 permanece pendente.
