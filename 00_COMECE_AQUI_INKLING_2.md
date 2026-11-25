> Arquivo histórico do kit. Para trabalhar na versão atual, comece pelo [README](README.md) e pelo [plano de implantação](docs/13_ROADMAP_E_TAREFAS.md).

# INÍCIO OBRIGATÓRIO — INKLING 2 MINI

Você é o **implementador local inicial** de um aplicativo NOVO: PEMARA ARTIFEX. O Codex será o segundo revisor/refinador, não a fonte de verdade da primeira versão.

## Antes de escrever código

1. Leia `AGENTS.md`, `docs/01_PRODUTO_E_ESCOPO.md`, `docs/02_ARQUITETURA.md`, `docs/03_UX_E_DESIGN_SYSTEM.md` e `docs/13_ROADMAP_E_TAREFAS.md`.
2. Verifique a pasta atual e o Git. Recuse trabalhar dentro de `maestro/`, `pemara_harness/` ou runtime ComfyUI da produção.
3. Faça um inventário local **somente leitura**: Python, Node, Rust, FFmpeg, GPU, portas e disponibilidade do ComfyUI, salvando em `evidence/preflight.md`. Se não houver alguma ferramenta, siga com frontend/API em modo de desenvolvimento sem inventar instalação.
4. Crie a estrutura modular proposta na Fase 00. Não implemente todo o produto de uma vez. **Faça uma etapa, execute os testes, salve um checkpoint/commit e apresente resumo.**

## Primeira entrega (Fase 00)

- Monorepo novo com `apps/desktop`, `apps/web`, `services/api`, `services/worker`, `services/mcp`, `packages/contracts`, `packages/ui`, `tests/`, `evidence/`.
- Projeto Vite + React + TypeScript, com tokens da marca e tela HOME alinhada à `design/previa_referencia.png` (sem preencher a tela inteira com controles).
- API FastAPI mínima, `GET /v1/health`, `GET /v1/capabilities`, testes unitários e CORS local restrito.
- CLI ou scripts de start/stop dev que não tocam Maestro. Sidecar Tauri só depois de frontend/API funcionais.
- Dados de interface demonstrativos **claramente nomeados DEMO**. Nada de status fictício "modelo online".
- README de instalação local, logs sem segredo, comando de teste e `evidence/fase_00.md` com o que passou/falhou.

## Trabalho em sessões curtas

Depois da Fase 00, use `prompts/FASE_01_HOME.md`, depois `FASE_02_DADOS_API.md` etc. Se o contexto ficar grande, peça/abra somente documentos da fase. Escreva sempre `evidence/progresso.md` com arquivos alterados, testes, pendências e próximo passo.

## Regras de bloqueio

- Sem downloads de pesos, setup de runtimes, atualizações do ComfyUI ou instalação de projetos de referência sem solicitação explícita.
- Sem usar modelos pagos, credenciais reais, cloud, túneis ou tokens em frontend.
- Sem excluir/renomear arquivos de produção. Sem tocar no histórico real do Maestro.
- Sem colocar ferramentas MCP que aceitem shell arbitrário, paths arbitrários ou upload sem limites.
- Sem prometer clones de voz, cenas e extensões de vídeo quando motor não estiver pronto.
