# PROMPT — FASE 06: Codex/Artifex MCP

Leia `docs/09_CODEX_MCP.md`. Criar `services/mcp` com servidor **MCP ARTIFEX** e ferramentas tipadas list/read e propostas. Criar bridge para **Codex App Server** atual, não um servidor Codex MCP obsoleto. Preservar login do usuário externo ao app, sem chaves no UI.

Em um projeto aberto, agente pode listar cenas, identificar versões e sugerir retake ou criar draft/plan. O host apresenta mudança para aprovação. Operação de gerar, gastar, clonar voz, deletar ou editar timeline requer autorização por usuário e limites. Não dar shell genérico. Testes de conexão, tool authorization, prompt injection, offline e timeout; Studio continua gerando sem Codex.
