# PROMPT — FASE 00: Fundação técnica (Inkling 2 Mini)

Você já leu `AGENTS.md`, `00_COMECE_AQUI_INKLING_2.md` e os docs 01/02/03/13. Faça APENAS Fase 00. Não altere Maestro, pesos, ComfyUI ou instalações globais.

## Entrega

1. Preflight somente leitura do Windows: Node/npm, Python, Rust/Cargo se instalado, FFmpeg, versão do ComfyUI se já responder local, porta 8188, arquitetura. Escrever `evidence/preflight.md`; não instalar nada automaticamente.
2. Monorepo modular com `apps/web`, `apps/desktop`, `services/api`, `services/worker`, `services/mcp`, `packages/ui`, `packages/contracts`, `tests`, `evidence`.
3. Inicializar Vite React TS + eslint/typecheck e design tokens de `design/tokens.css`. Criar Home com sidebar curta, hero, 3 cartões, projetos recentes DEMO e painel Nova criação com botões que alteram contexto. Confirmar ações via estados sem render real.
4. Inicializar FastAPI em `services/api`: GET /v1/health e /v1/capabilities; a resposta correta para modelos ausentes é `unavailable`, não `ready`.
5. Criar scripts para iniciar/encerrar dev sem afetar serviços existentes; porta API dev diferente das do Maestro, configurável.
6. Testes de schema/cors/health e frontend. Capturas, validação de teclado, build e evidencia `evidence/fase_00.md`.

## Critérios de aceite

Sem scroll horizontal, sem ``Gerar`` fingindo sucesso, sem arquivos maiores que ~500 linhas sem justificativa, sem shell de usuário por HTTP, sem alterar caminho antigo. Todos os textos pt-BR e docs de como rodar.

## Resposta

Mostre diff/arquivos, o que foi executado, testes com pass/fail e próximo prompt. Se faltar dependência, diagnostique e continue sem prometer instalação.
