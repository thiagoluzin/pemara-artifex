# ARTIFEX — Progresso

**24/11/2026. Fase 03 implementada, com aceite em GPU pendente.** Imago conecta o Codex, o MCP do ARTIFEX e a fila ao ComfyUI dedicado para o perfil H3 Image. Os testes com fixture chegaram ao recibo e à Biblioteca. O primeiro pedido real foi bloqueado na política de ferramenta e a correção passou na chamada local do App Server instalado. [Evidências](fase_03.md)

**24/11/2026. Fase 02 concluída.** Projetos, episódios, cenas, takes e mídia persistem no SQLite e na raiz de arquivos do ARTIFEX. Projetos e Biblioteca estão acessíveis na Home. O histórico guarda as revisões e o backup copia os originais com SHA-256 verificado. Os 43 testes passaram. [Evidências e capturas](fase_02.md)

A próxima etapa é a [Fase 03](../prompts/FASE_03_MOTORES.md), com qualificação de motores e o primeiro fluxo de geração pelo ComfyUI.

**24/11/2026. Fase 01 concluída.** A Home envia pedidos em texto pelo Codex App Server e acompanha a resposta, o cancelamento e a reconexão. A sessão local está em `5178`, com API em `8016` e ponte habilitada pelo host. Os 31 testes passaram. A [evidência da fase](fase_01.md) registra o teste no Codex instalado, o fluxo completo com fixture e as capturas.

A próxima etapa é a [Fase 02](../prompts/FASE_02_DADOS_API.md), com persistência de projetos, episódios, cenas, takes e biblioteca.

**24/11/2026. Fase 00 concluída.** O Codex assumiu a implementação do ARTIFEX. A Home de desenvolvimento roda na porta `5178`, com API na `8016`. Build, lint e 17 testes passaram. Os checkpoints e as capturas estão na [evidência da fase](fase_00.md).

O fluxo principal é conversa em linguagem natural com o Codex. O Codex aciona as ferramentas do ARTIFEX para criar com ComfyUI ou editar o projeto na aba Continuação e edição. O [roadmap](../docs/13_ROADMAP_E_TAREFAS.md) antecipa a ponte com App Server para a [Fase 01](../prompts/FASE_01_HOME.md).
