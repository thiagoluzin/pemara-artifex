# 13 — Roadmap para Inkling 2 Mini (execução incremental)

## Regras de escopo e ordem

Inkling implementa a base em **incrementos pequenos**, preferencialmente 1 módulo + 1 conjunto de testes por sessão. Codex depois revisa arquitetura, segurança e refinamento UX, sem reescrever do zero. Não iniciar fase seguinte enquanto a anterior tiver falha bloqueante.

| Fase | Escopo | Entregável comprovável |
|---|---|---|
| 00 | Preparar monorepo, preflight, API mínima, front Vite e tokens | Home compilando; API /health e /capabilities |
| 01 | Home refinada + painel contextual Cinema/Imago/Sonus | Componente acessível responsivo e formulários validados |
| 02 | Persistência projetos/episódios/cenas/takes/assets | CRUD + testes reinício + biblioteca |
| 03 | Catálogo modelos/LoRAs/perfis e Comfy adapter isolado | Preflight correto, 1 job qualificado e recibo |
| 04 | Cinema: storyboard, versões, aprovação, timeline básica | Projeto com 3 takes, comparação e export de mídia existente |
| 05 | Sonus: voz/música/SFX adapter | Job real qualificado e biblioteca de áudio |
| 06 | MCP ARTIFEX + Codex App Server bridge | Proposta e aprovação pelo agente sem bypass |
| 07 | Pacote Tauri Windows, instalador, backup, UX polish | Instalação limpa e recuperação |
| 08 | Codex review/QA/otimização | Auditoria, correções e benchmarks antes de release |

## Backlog de engenharia (IDs)

- **A-001:** gerar estrutura e scripts dev sem modificar o Maestro.
- **A-002:** componentes Home com sidebar e 3 entradas; tokens visuais.
- **A-003:** fluxo Form de criação tipado Cinema/Imago/Sonus.
- **A-004:** API health/capabilities e schemas versionados.
- **A-005:** SQLite migrations `projects`, `episodes`, `scenes`, `takes`, `assets`, `jobs`.
- **A-006:** biblioteca com thumbnail/asset registries e checksum.
- **A-007:** catálogo `EngineRegistry` e validação capabilities.
- **A-008:** indexador LoRA + família/compatibilidade/licença.
- **A-009:** fila durável + ownership GPU + protocolo de cancelamento.
- **A-010:** adapter ComfyUI de uma engine qualificada; smoke de 1 output.
- **A-011:** projeto Cinema cenas/takes/versões/revisões.
- **A-012:** timeline e export FFmpeg.
- **A-013:** música/voz/SFX via 1 provider qualificado.
- **A-014:** MCP read-only inicial e propostas tipadas.
- **A-015:** Codex Bridge com aprovação host-owned.
- **A-016:** Tauri sidecar Windows, logs e distribuição.
- **A-017:** projeto demo original e screenshots/responsividade.
- **A-018:** catálogo de licenças, SBOM, backup/restore.

## Critério de priorização

Valor ao criador + estabilidade primeiro. Não dar prioridade a 20 motores se 1 não gera com qualidade consistente. UX simples e pipeline 100% honesto têm maior prioridade que recursos experimentais.

## Padrão de entrega ao revisor Codex

- Branch `inkling/phase-XX`, PR/diff, arquivos alterados, `evidence/`, testes, TODOs, riscos.
- Codex valida schemas, regressões, comandos de build e licenças; se refinar, criar commits isolados.
- Revisor não ativa cloud nem muda paths/instalação sem autorização.
