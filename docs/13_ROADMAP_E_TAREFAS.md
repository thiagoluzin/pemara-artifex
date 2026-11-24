# 13 — Roadmap para Inkling 2 Mini (execução incremental)

## Regras de escopo e ordem

O Codex conduz a implementação em **incrementos pequenos**, com testes e evidência em cada fase. Corrigir falhas bloqueantes antes de iniciar a fase seguinte. Entregar o primeiro pedido em linguagem natural ponta a ponta antes de expandir Cinema e Sonus.

| Fase | Escopo | Entregável comprovável |
|---|---|---|
| 00 | Preparar monorepo, preflight, API mínima, front Vite e tokens | Home compilando; API /health e /capabilities |
| 01 | Conversa em linguagem natural e transporte local pelo Codex App Server | Pedido chega à ponte, resposta aparece no ARTIFEX e o app mostra erros de sessão com clareza |
| 02 | Persistência projetos/episódios/cenas/takes/assets | CRUD + testes reinício + biblioteca |
| 03 | Catálogo de motores e primeiro fluxo Codex → MCP ARTIFEX → fila → ComfyUI | Pedido em linguagem natural resulta em job qualificado e recibo |
| 04 | Cinema, timeline e aba Continuação e edição com Codex | Projeto com versões e comparação. Pedido ao Codex cria revisão da montagem e permite prévia de mídia existente |
| 05 | Sonus: voz/música/SFX adapter | Job real qualificado e biblioteca de áudio |
| 06 | Cobertura completa do MCP, permissões e recuperação da ponte | Casos de autorização, queda de conexão e revisão concorrente validados |
| 07 | Pacote Tauri Windows, instalador, backup, UX polish | Instalação limpa e recuperação |
| 08 | Codex review/QA/otimização | Auditoria, correções e benchmarks antes de release |

## Backlog de engenharia (IDs)

- **A-001:** gerar estrutura e scripts dev sem modificar o Maestro.
- **A-002:** componentes Home com sidebar e 3 entradas; tokens visuais.
- **A-003:** painel de pedidos em linguagem natural para Cinema, Imago e Sonus.
- **A-004:** API health/capabilities e schemas versionados.
- **A-005:** SQLite migrations `projects`, `episodes`, `scenes`, `takes`, `assets`, `jobs`.
- **A-006:** biblioteca com thumbnail/asset registries e checksum.
- **A-007:** catálogo `EngineRegistry` e validação capabilities.
- **A-008:** indexador LoRA + família/compatibilidade/licença.
- **A-009:** fila durável + ownership GPU + protocolo de cancelamento.
- **A-010:** adapter ComfyUI de uma engine qualificada; smoke de 1 output.
- **A-011:** projeto Cinema cenas/takes/versões/revisões.
- **A-012:** timeline versionada, edição pelo Codex e export FFmpeg.
- **A-013:** música/voz/SFX via 1 provider qualificado.
- **A-014:** MCP ARTIFEX com contexto, propostas e ferramentas tipadas para geração e edição.
- **A-015:** ponte Codex App Server com autorização pelo host. Começar pelo transporte na Fase 01.
- **A-016:** Tauri sidecar Windows, logs e distribuição.
- **A-017:** projeto demo original e screenshots/responsividade.
- **A-018:** catálogo de licenças, SBOM, backup/restore.

## Critério de priorização

Valor ao criador + estabilidade primeiro. Não dar prioridade a 20 motores se 1 não gera com qualidade consistente. UX simples e pipeline 100% honesto têm maior prioridade que recursos experimentais.

## Padrão de entrega por fase

- Checkpoint Git identificado pela fase, arquivos alterados, testes e pendências em `evidence/`.
- Validar schemas, regressões, comandos de build e licenças pertinentes.
